"""
API мини-приложения (кабинет продавца в Telegram). Работает облачной функцией Yandex Cloud —
её адрес открывается из России без VPN. Telegram оттуда недоступен, поэтому уведомления
кладутся в очередь в базе, а отправляет их бот на Vercel.

Запрос: POST, тело — JSON (Content-Type: text/plain, чтобы браузер не делал лишний запрос CORS):
  {"initData": "<Telegram.WebApp.initData>", "action": "...", ...}
Пользователь определяется только по подписанным Telegram данным initData.
"""
import base64
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import sys
import time
from datetime import date
from pathlib import Path
from urllib.parse import parse_qsl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acquiring
import community
import robokassa
import index  # noqa: E402
from index import CAT_BY_ID, CATEGORIES, MAX_PHOTOS, MAX_PRODUCTS, MAX_SELLERS_PER_USER, PUBLIC_BASE, Conflict, btn, esc, kb, new_id  # noqa: E402

MAX_IMAGE_BYTES = 2_500_000
CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "86400",
}


class ApiError(Exception):
    def __init__(self, message, code=400):
        super().__init__(message)
        self.code = code


def check_init_data(init_data, token, max_age=7 * 86400, now=None):
    """Проверка подписи Telegram (WebApp initData). Возвращает пользователя или None."""
    if not init_data or not token:
        return None
    entries = parse_qsl(init_data, keep_blank_values=True)
    pairs = dict(entries)
    if len(pairs) != len(entries):
        return None
    received = pairs.pop("hash", "")
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not received or not hmac.compare_digest(calc, received):
        return None
    try:
        age = (time.time() if now is None else now) - int(pairs.get("auth_date", "0"))
        if age < -60 or age > max_age:
            return None
        user = json.loads(pairs.get("user", "{}"))
    except (ValueError, TypeError):
        return None
    return user if isinstance(user, dict) and type(user.get("id")) is int and user["id"] > 0 else None


# ---------------------------------------------------------------- вид данных для мини-приложения

def seller_out(bot, s):
    reqs = [r for r in bot.db.get("promo_requests", {}).values() if r["sid"] == s["id"]]
    last = max(reqs, key=lambda r: r["created"]) if reqs else None
    return {
        "id": s["id"], "name": s["name"], "category": s.get("category", "other"), "city": s.get("city", ""),
        "description": s.get("description", ""), "address": s.get("address", ""), "phone": s.get("phone", ""),
        "whatsapp": bool(s.get("whatsapp")), "telegram": s.get("telegram", ""), "instagram": s.get("instagram", ""),
        "logo": s.get("logo", ""), "cover": s.get("cover", ""), "status": s["status"], "partner": bool(s.get("partner")),
        "promo_until": int(s["promo_until"]) if bot.promo_active(s) else 0,
        "orders": acquiring.history(bot, s["id"]),
        "offers": index.seller_offers(s),
        "promo_request": {k: last[k] for k in ("id", "days", "price", "status")} if last and last["status"] in ("new", "claimed") else None,
        "products": [
            {"id": p["id"], "title": p["title"], "price": p.get("price"), "old_price": p.get("old_price"),
             "unit": p.get("unit", ""), "description": p.get("description", ""), "images": p.get("images", [])}
            for p in sorted(s["products"].values(), key=lambda x: x["created"])
        ],
        "created": int(s["created"]),
    }


def me(bot, uid, user):
    community.touch(bot, uid, "miniapp")
    u = bot.user(uid)
    if user.get("username") and u.get("username") != user["username"]:
        u["username"] = user["username"]
        bot.dirty = True
    admin = bot.is_admin(uid)
    out = {
        "user": {"id": uid, "first_name": user.get("first_name", ""), "username": user.get("username", "")},
        "admin": admin, "owner": uid == bot.db.get("owner"),
        "listing_fee_enabled": acquiring.listing_fee_enabled(),
        "sellers": [seller_out(bot, s) for s in sorted(bot.my_sellers(uid), key=lambda x: x["created"])],
        "categories": [{"id": c["id"], "name": c["names"]["ru"]} for c in CATEGORIES],
        "prices": bot.promo_prices(),
        "limits": {"sellers": MAX_SELLERS_PER_USER, "products": MAX_PRODUCTS, "photos": MAX_PHOTOS},
        "bot": bot.db.get("bot_username", ""),
    }
    if admin:
        out["moderation"] = moderation(bot)
    if out["owner"]:
        out["inbox_counts"] = {
            "tickets": sum(t.get("status") not in ("closed", "rejected") for t in bot.db.get("feedback_tickets", {}).values()),
            "places": sum(p.get("status") == "pending" for p in bot.db["places"].values()),
        }
    out["tickets"] = community.inbox(bot, uid, {})
    out["places"] = community.places(bot, uid, {})
    return out


def moderation(bot):
    sellers = bot.db["sellers"].values()
    return {
        "pending": [seller_out(bot, s) for s in sellers if s["status"] == "pending"],
        "all": [{"id": s["id"], "name": s["name"], "status": s["status"], "partner": bool(s.get("partner")),
                 "promo_until": int(s["promo_until"]) if bot.promo_active(s) else 0, "products": len(s["products"])}
                for s in sorted(sellers, key=lambda x: -x["created"])],
        "promo": [dict(r, seller=(bot.db["sellers"].get(r["sid"]) or {}).get("name", "—"),
                       username=bot.user(r["uid"]).get("username", ""))
                  for r in sorted(bot.db.get("promo_requests", {}).values(), key=lambda x: x["created"]) if r["status"] == "claimed"],
        "reviews": [dict({k: r[k] for k in ("id", "target", "r", "t", "n", "d") if k in r},
                         target_name=bot.review_target(r["target"]) or "—")
                    for r in sorted(bot.db.get("reviews_pending", {}).values(), key=lambda x: x["d"])],
    }


# ---------------------------------------------------------------- проверки ввода

def text(v, limit, required=False, what="поле"):
    v = " ".join(str(v or "").split()) if limit < 200 else str(v or "").strip()
    if len(v) > limit:
        raise ApiError(f"В поле «{what}» не больше {limit} символов")
    if required and len(v) < 2:
        raise ApiError(f"Заполните {what}")
    return v


def image_path(v):
    v = str(v or "").strip()
    if v and not v.startswith(PUBLIC_BASE + "img/"):
        raise ApiError("Неверная картинка")
    return v


def seller_fields(f):
    if not isinstance(f, dict) or not isinstance(f.get("category", ""), str):
        raise ApiError("Проверьте данные компании")
    out = {
        "name": text(f.get("name"), 60, True, "название"),
        "category": f.get("category") if f.get("category") in CAT_BY_ID else "other",
        "city": text(f.get("city"), 60, True, "город"),
        "description": text(f.get("description"), 600),
        "address": text(f.get("address"), 150),
        "logo": image_path(f.get("logo")),
        "cover": image_path(f.get("cover")),
    }
    phone = str(f.get("phone") or "").strip()
    out["phone"] = index.clean_phone(phone) if phone else ""
    if phone and not out["phone"]:
        raise ApiError("Телефон: например +7 928 123-45-67")
    out["whatsapp"] = out["phone"] if f.get("whatsapp") and out["phone"] else ""
    for k in ("telegram", "instagram"):
        raw = str(f.get(k) or "").strip()
        out[k] = index.clean_handle(raw) if raw else ""
        if raw and not out[k]:
            raise ApiError(("Telegram" if k == "telegram" else "Instagram") + ": имя вида @shop")
    return out


def product_fields(f):
    if not isinstance(f, dict):
        raise ApiError("Проверьте данные товара")
    images = f.get("images", [])
    if not isinstance(images, list) or len(images) > MAX_PHOTOS:
        raise ApiError(f"Для товара можно добавить не больше {MAX_PHOTOS} фотографий")

    def price(v):
        if v in (None, ""):
            return None
        p = index.parse_price(str(v))
        if p is None:
            raise ApiError("Цена: только число")
        return p
    images = [image_path(x) for x in images]
    return {
        "title": text(f.get("title"), 80, True, "название товара"),
        "price": price(f.get("price")),
        "old_price": price(f.get("old_price")),
        "unit": text(f.get("unit"), 20),
        "description": text(f.get("description"), 600),
        "images": [x for x in images if x],
    }


def own_seller(bot, uid, sid):
    s = bot.db["sellers"].get(str(sid or ""))
    if not bot.can_edit(uid, s):
        raise ApiError("Компания не найдена", 404)
    return s


def admin_only(bot, uid):
    if not bot.is_admin(uid):
        raise ApiError("Нет доступа", 403)


# ---------------------------------------------------------------- действия

def delivery_receipt(bot, uid, req, scope, rows, fields):
    """Deduplicate a form submission, including a retry after the private commit.
    The client reuses one request_id for the life of a form. Previous clients
    may omit it. Receipts stay private, expire after seven days and do not hold
    customer input. Removed rows must not be re-created by a delayed request.
    """
    if "request_id" not in req:
        return None, None
    now = int(time.time())
    key = f"{uid}:{scope}:{community.request_nonce(req)}"
    records = bot.db.get("shop_create_receipts", {})
    record = records.get(key)
    if record and record["until"] > now:
        current = rows.get(record["id"])
        if current is None or any(current.get(k) != v for k, v in fields.items()):
            raise ApiError("Данные уже сохранялись. Откройте список и проверьте карточку перед изменением.", 409)
        return current, None
    if len(records) >= 128:
        bot.db["shop_create_receipts"] = {k: v for k, v in records.items() if v["until"] > now}
    return None, key


def record_delivery(bot, key, item_id):
    if key:
        bot.db.setdefault("shop_create_receipts", {})[key] = {
            "id": item_id, "until": int(time.time()) + 7 * 86400,
        }


def act_seller_save(bot, uid, req):
    f = seller_fields(req.get("fields") or {})
    sid = req.get("sid")
    if sid:
        s = own_seller(bot, uid, sid)
        s.update(f)
        bot.after_seller_edit(uid, s, "данные компании (кабинет)")
        return {"seller": seller_out(bot, s)}
    existing, receipt = delivery_receipt(bot, uid, req, "seller", bot.db["sellers"], f)
    if existing is not None:
        return {"seller": seller_out(bot, own_seller(bot, uid, existing["id"]))}
    if len(bot.my_sellers(uid)) >= MAX_SELLERS_PER_USER and not bot.is_admin(uid):
        raise ApiError(f"Не больше {MAX_SELLERS_PER_USER} компаний на одного продавца")
    sid = new_id("s")
    admin = bot.is_admin(uid)
    s = dict(f, id=sid, lat=None, lon=None, **acquiring.new_listing(admin), partner=False,
             owners=[uid], created=time.time(), products={})
    bot.db["sellers"][sid] = s
    record_delivery(bot, receipt, sid)
    bot.changed(s)
    if not admin:
        bot.notify_admins("🆕 <b>Новая компания на проверку</b> (из кабинета)\n\n" + bot.seller_text(s), bot.moderation_kb(s))
    return {"seller": seller_out(bot, s)}


def act_seller_delete(bot, uid, req):
    s = own_seller(bot, uid, req.get("sid"))
    if acquiring.active_order(bot, s["id"]):
        raise ApiError("Дождитесь завершения банковского заказа перед удалением.", 409)
    del bot.db["sellers"][s["id"]]
    bot.dirty = bot.catalog_dirty = True
    if not bot.is_admin(uid):
        bot.notify_admins(f"🗑 Продавец удалил компанию «{esc(s['name'])}».")
    return {"ok": True}


def act_seller_visibility(bot, uid, req):
    s = own_seller(bot, uid, req.get("sid"))
    visible = req.get("visible", s["status"] == "hidden")
    if type(visible) is not bool:
        raise ApiError("Неверное состояние видимости.")
    if not bot.set_visibility(s, visible):
        raise ApiError("Показывать и скрывать можно только одобренную компанию.", 409)
    return {"seller": seller_out(bot, s)}


def act_product_save(bot, uid, req):
    s = own_seller(bot, uid, req.get("sid"))
    f = product_fields(req.get("fields") or {})
    pid = req.get("pid")
    if pid:
        p = s["products"].get(pid)
        if not p:
            raise ApiError("Товар не найден", 404)
        p.update(f)
        what = "товар: " + f["title"]
    else:
        existing, receipt = delivery_receipt(bot, uid, req, "product:" + s["id"], s["products"], f)
        if existing is not None:
            return {"seller": seller_out(bot, s)}
        if len(s["products"]) >= MAX_PRODUCTS:
            raise ApiError(f"Не больше {MAX_PRODUCTS} товаров")
        pid = new_id("p")
        s["products"][pid] = dict(f, id=pid, created=time.time())
        record_delivery(bot, receipt, pid)
        what = "новый товар: " + f["title"]
    bot.after_seller_edit(uid, s, what)
    return {"seller": seller_out(bot, s)}


def act_product_delete(bot, uid, req):
    s = own_seller(bot, uid, req.get("sid"))
    if s["products"].pop(str(req.get("pid") or ""), None) is None:
        raise ApiError("Товар не найден", 404)
    bot.changed(s)
    return {"seller": seller_out(bot, s)}


def act_offer_save(bot, uid, req):
    s = own_seller(bot, uid, req.get("sid"))
    offers = s.setdefault("offers", {})
    offer_id = req.get("offer_id")
    if offer_id:
        current = offers.get(str(offer_id))
        if not current or current.get("removed"):
            raise ApiError("Акция не найдена", 404)
    else:
        nonce = community.request_nonce(req)
        current = next((offer for offer in offers.values() if offer.get("request_id") == nonce), None)
        if current:
            return {"seller": seller_out(bot, s)}
        offer_id = new_id("o")
        current = {"id": offer_id, "request_id": nonce}

    fields = req.get("fields")
    if not isinstance(fields, dict):
        raise ApiError("Заполните данные акции")
    title = community.bounded_text(fields.get("title"), 80, 2)
    conditions = community.bounded_text(fields.get("conditions"), 600, 2)
    until = fields.get("valid_until")
    try:
        last_day = date.fromisoformat(until)
    except (TypeError, ValueError):
        raise ApiError("Укажите дату окончания акции")
    if last_day.isoformat() != until or last_day < index.offer_today():
        raise ApiError("Выберите сегодняшнюю или будущую дату окончания")
    current.update(title=title, conditions=conditions, valid_until=until)
    offers[offer_id] = current
    bot.after_seller_edit(uid, s, "акция магазина: " + title)
    return {"seller": seller_out(bot, s)}


def act_offer_delete(bot, uid, req):
    s = own_seller(bot, uid, req.get("sid"))
    offers = s.get("offers", {})
    offer_id = str(req.get("offer_id") or "")
    current = offers.get(offer_id)
    if not current:
        raise ApiError("Акция не найдена", 404)
    if not current.get("removed"):
        # Keep the original nonce so a delayed create retry cannot reopen a finished offer.
        offers[offer_id] = {"removed": True, "request_id": current["request_id"]}
        bot.changed(s)
    return {"seller": seller_out(bot, s)}


def act_photo(bot, uid, req):
    """Фото с телефона (уже уменьшенное в мини-приложении): base64 JPEG/PNG → публичная картинка."""
    s = own_seller(bot, uid, req.get("sid")) if req.get("sid") else None
    if s is None and len(bot.my_sellers(uid)) >= MAX_SELLERS_PER_USER and not bot.is_admin(uid):
        raise ApiError("Сначала сохраните компанию")
    try:
        data = base64.b64decode(str(req.get("data") or "").split(",")[-1], validate=True)
    except ValueError:
        raise ApiError("Не удалось прочитать фото")
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise ApiError("Фото слишком большое")
    if data[:3] == b"\xff\xd8\xff":
        ext, ctype = "jpg", "image/jpeg"
    elif data[:8] == b"\x89PNG\r\n\x1a\n":
        ext, ctype = "png", "image/png"
    else:
        raise ApiError("Нужна фотография (JPEG или PNG)")
    folder = s["id"] if s else f"u{uid}"
    key = f"img/{folder}/{secrets.token_hex(6)}.{ext}"
    bot.st.put(key, data, ctype, cache="public, max-age=31536000, immutable")
    return {"url": PUBLIC_BASE + key}


def act_promo_claim(bot, uid, req):
    r = bot.promo_claim(uid, str(req.get("rid") or ""))
    if not r:
        raise ApiError("Заявка не найдена", 404)
    return {"request": {k: r[k] for k in ("id", "days", "price", "status")}}


def act_mod_seller(bot, uid, req):
    admin_only(bot, uid)
    action = req.get("do")
    if action not in ("ok", "no", "hide", "partner"):
        raise ApiError("Неизвестное действие")
    sid = str(req.get("sid") or "")
    s = bot.db["sellers"].get(sid)
    if not s:
        raise ApiError("Компания не найдена.", 404)
    if action == "hide" and s["status"] not in ("approved", "hidden"):
        raise ApiError("Скрыть можно опубликованную компанию.", 409)
    partner = req.get("partner")
    if "partner" in req and type(partner) is not bool:
        raise ApiError("Неверное значение признака партнёра.")
    bot.moderate(uid, action, sid, partner=partner)
    return {"moderation": moderation(bot)}


def act_mod_promo(bot, uid, req):
    admin_only(bot, uid)
    bot.promo_decide(uid, "ok" if req.get("do") == "ok" else "no", str(req.get("rid") or ""))
    return {"moderation": moderation(bot)}


def act_mod_review(bot, uid, req):
    admin_only(bot, uid)
    if req.get("do") not in ("ok", "no"):
        raise ApiError("Укажите действие с отзывом")
    bot.moderate_review(uid, req["do"], str(req.get("rid") or ""))
    return {"moderation": moderation(bot)}


def act_settings(bot, uid, req):
    if uid != bot.db.get("owner"):
        raise ApiError("Нет доступа", 403)
    p = req.get("prices") or {}
    try:
        prices = {"7": int(p.get("7")), "30": int(p.get("30"))}
    except (TypeError, ValueError):
        raise ApiError("Цены — числа")
    if min(prices.values()) < 1:
        raise ApiError("Цены — больше нуля")
    bot.db["promo_prices"] = prices
    bot.dirty = True
    return {"prices": bot.promo_prices()}


ACTIONS = {
    "seller_save": act_seller_save, "seller_delete": act_seller_delete, "seller_visibility": act_seller_visibility,
    "product_save": act_product_save, "product_delete": act_product_delete, "photo": act_photo,
    "offer_save": act_offer_save, "offer_delete": act_offer_delete,
    "promo_claim": act_promo_claim,
    "mod_seller": act_mod_seller, "mod_promo": act_mod_promo, "mod_review": act_mod_review, "settings": act_settings,
}
ACTIONS.update(community.ACTIONS)
ACTIONS["account_code"] = lambda bot, uid, req: {"code": acquiring.account_code(bot, uid)}

# Сообщения владельцу, которые бот отправляет «от себя» при модерации, в кабинете не нужны —
# их получит продавец (через очередь), а владельцу хватит обновлённого экрана.


def run(req, storage_factory, token):
    """Выполнить запрос мини-приложения. storage_factory(bucket) даёт хранилище (в тестах — поддельное)."""
    user = check_init_data(req.get("initData", ""), token)
    if not user:
        raise ApiError("Откройте кабинет из бота заново", 401)
    uid = user["id"]
    action = req.get("action", "me")
    for attempt in range(4):
        tg = index.OutboxTelegram()
        bot = index.Bot(storage_factory(None), tg, token, data=storage_factory(index.DATA_BUCKET))
        if action == "me":
            result = me(bot, uid, user)
        elif action in ACTIONS:
            result = ACTIONS[action](bot, uid, req)
            # The Mini App shows the result in place. Keep notifications to other recipients.
            bot.db["outbox"] = [m for m in bot.db.get("outbox", []) if not (m[0] == "sendMessage" and m[1].get("chat_id") == uid)]
            if action not in ("photo", "private_photo", "private_photo_upload", "users", "tickets", "my_places", "ticket"):
                result.setdefault("me", me(bot, uid, user))
        else:
            raise ApiError("Неизвестное действие")
        try:
            bot.save()
            return result
        except Conflict:
            time.sleep(0.25 * (attempt + 1))
    raise ApiError("Сервер занят, попробуйте ещё раз", 503)


HTML_HEADERS = {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
}
PORTAL_FILES = Path(__file__).resolve().parent


def public_operator_dict():
    try:
        configured = json.loads((PORTAL_FILES / "public_operator.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        configured = {}
    if not isinstance(configured, dict):
        configured = {}
    fields = {k: os.getenv(env, configured.get(k)) for k, env in (
        ("name", "PUBLIC_SELLER_NAME"), ("inn", "PUBLIC_SELLER_INN"), ("email", "PUBLIC_SUPPORT_EMAIL"))}
    if not all(isinstance(value, str) for value in fields.values()):
        return None
    fields = {k: value.strip() for k, value in fields.items()}
    if not fields["name"] or len(fields["name"]) > 160 or not fields["name"].isprintable():
        return None
    if not re.fullmatch(r"[0-9]{12}", fields["inn"]):
        return None
    if len(fields["email"]) > 254 or not re.fullmatch(
            r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", fields["email"]):
        return None
    return fields


def public_portal_info(factory, provider):
    # An anonymous page must never initialise a Bot, migrate the database, or run queued operations.
    raw = factory(index.DATA_BUCKET).get(index.DB_KEY)
    if raw is None:
        raise ApiError("Не удалось загрузить тарифы.", 503)
    prices = index.PromoMixin.prices_from(json.loads(raw))
    operator = public_operator_dict()
    local_offer = provider.portal + "?page=offer" if acquiring.secure_url(provider.portal) else ""
    external = provider.offer if acquiring.secure_url(provider.offer) else ""
    offer = external if external and external != local_offer else local_offer if operator else ""
    paid_listing = acquiring.listing_fee_enabled()
    return {"prices": {days: prices[days] for days in ("7", "30")}, "listing_fee_enabled": paid_listing,
            "listing_price": acquiring.LISTING_AMOUNT // 100 if paid_listing else 0,
            "offer": offer, "operator": operator, "ready": bool(provider.ready and offer),
            "test": bool(provider.test)}


def public_offer_html():
    operator = public_operator_dict()
    if not operator:
        return ('<!doctype html><html lang="ru"><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Условия продвижения ZikrTime</title>'
                '<main><h1>Условия продвижения ZikrTime</h1><p>Публичная оферта пока не опубликована. '
                'Условия и реквизиты исполнителя появятся после подтверждения владельцем.</p>'
                '<p><a href="?">Вернуться на сайт ZikrTime</a></p></main></html>')
    template = (PORTAL_FILES / "offer.html").read_text(encoding="utf-8")
    values = {"OPERATOR_NAME": operator["name"], "OPERATOR_INN": operator["inn"], "SUPPORT_EMAIL": operator["email"]}
    return re.sub(r"\{\{(OPERATOR_NAME|OPERATOR_INN|SUPPORT_EMAIL)\}\}",
                  lambda m: html.escape(values[m.group(1)], quote=True), template)


def handler(event, context):
    """Точка входа облачной функции Yandex Cloud (HTTP)."""
    if (event.get("httpMethod") or "POST").upper() == "OPTIONS":
        return {"statusCode": 204, "headers": CORS, "body": ""}
    method = (event.get("httpMethod") or "POST").upper()
    query = event.get("queryStringParameters") or {}
    if method == "GET":
        body = (public_offer_html() if query.get("page") == "offer"
                else (PORTAL_FILES / "seller.html").read_text(encoding="utf-8"))
        return {"statusCode": 200, "headers": HTML_HEADERS, "body": body}
    if method != "POST":
        return {"statusCode": 405, "body": ""}
    body = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    try:
        if len(body) > 3_600_000:
            raise ApiError("Запрос слишком большой", 413)
        if query.get("event") == "robokassa":
            pairs = parse_qsl(body, keep_blank_values=True)
            req = dict(pairs)
            if len(pairs) != len(req):
                raise ApiError("Повторяющиеся параметры")
        else:
            req = json.loads(body)
        if not isinstance(req, dict):
            raise ApiError("Неверный запрос")
        token = (getattr(context, "token", None) or {}).get("access_token", "") if context else ""
        def factory(bucket):
            return index.make_storage(token, bucket)
        callback = query.get("event") in ("tbank", "robokassa")
        if callback or req.get("portal") is True:
            try:
                provider = robokassa.Robokassa() if query.get("event") == "robokassa" else acquiring.Bank() if callback else acquiring.payment_provider()
                if not callback and req.get("op") == "public":
                    result = public_portal_info(factory, provider)
                else:
                    result = acquiring.dispatch(factory, provider, req, callback=callback)
                if isinstance(result, str):
                    return {"statusCode": 200, "headers": {"Content-Type": "text/plain"}, "body": result}
                return {"statusCode": 200, "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
                        "body": json.dumps(result, ensure_ascii=False)}
            except acquiring.CheckoutError as exc:
                return {"statusCode": exc.code, "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
                        "body": json.dumps({"error": str(exc)}, ensure_ascii=False)}
        result = run(req, factory, index.BOT_TOKEN)
        code = 200
    except (ApiError, community.CommunityError) as e:
        result, code = {"error": str(e)}, e.code
    except (ValueError, KeyError) as e:
        result, code = {"error": "Неверный запрос"}, 400
        print("bad request", repr(e))
    except Exception as e:
        print("api error", repr(e))
        result, code = {"error": "Ошибка сервера, попробуйте позже"}, 500
    return {"statusCode": code, "headers": dict(CORS, **{"Content-Type": "application/json; charset=utf-8"}),
            "body": json.dumps(result, ensure_ascii=False)}
