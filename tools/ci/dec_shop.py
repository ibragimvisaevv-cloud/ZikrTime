"""Verify the shop on a disposable Android device. Synthetic test profiles only."""
import json
import os
from pathlib import Path
import re
import subprocess
import time
import traceback
import hashlib
import xml.etree.ElementTree as ET

# Reuse the same UIAutomator and private debug preference helpers as the release screenshot suites.
exec(compile(Path("tools/ci/features_controls.py").read_text().split("mode = sys.argv[1]")[0],
             "android-ui-helpers", "exec"))

MEDIA = OUT / "catalog"
MEDIA.mkdir(parents=True, exist_ok=True)

RENTAL = "sfb443720"
PERFUME = "s24a178b0"
REPORT = {"source_commit": os.environ.get("GITHUB_SHA"), "checks": []}


def start_shop():
    shell("am", "start", "-S", "-W", "-n", PKG + "/.MainActivity",
          "--es", "qa_screen", "shop", "--es", "qa_lang", "ru", "--ez", "qa_onboarded", "true")
    time.sleep(1)


def back():
    shell("input", "keyevent", "KEYCODE_BACK")
    time.sleep(.6)


def check(ok, label):
    if not ok:
        raise AssertionError(label)
    REPORT["checks"].append(label)
    print("PASS",label,flush=True)


def wait_tag(tag):
    deadline = time.monotonic() + 15
    while True:
        tree = ui()
        if find_control(tree, tag) is not None:
            return tree
        if time.monotonic() > deadline:
            raise AssertionError("Expected visible UI control " + tag)
        time.sleep(.15)


def text_visible(tree, value):
    return any(value in (node.get("text", "") + "\n" + node.get("content-desc", ""))
               for node in tree.iter("node"))


def shot(name):
    (MEDIA / (name + ".xml")).write_text(ET.tostring(ui(),encoding="unicode"),encoding="utf-8")
    with (MEDIA / (name + ".png")).open("wb") as file:
        subprocess.run(["adb", "exec-out", "screencap", "-p"], stdout=file, check=True, timeout=40)


def put_catalog(data):
    root = prefs_tree()
    for key, value in {"fixture_mode":"default","shop_catalog": json.dumps(data, ensure_ascii=False),
                       "shop_catalog_at": str(int(time.time() * 1000)),
                       "reviews_json": json.dumps({"reviews":{"seller:"+RENTAL:{"n":4,"avg":4.5,"items":[{"r":r, "d":1795622400,"t":"QA review "+str(n),"n":"Test"+str(n)} for n,r in enumerate((5,4,5,4))]}}}),
                       "reviews_at":str(int(time.time()*1000)), "appearance": "dark"}.items():
        existing = next((n for n in root if n.get("name") == key), None)
        if existing is not None:
            root.remove(existing)
        ET.SubElement(root, "string", name=key).text = value
    write_tree(root)


def partner_pair():
    tree = wait_tag("shop_partner_" + RENTAL)
    nodes = [find_control(tree, "shop_partner_" + sid) for sid in (RENTAL, PERFUME)]
    assert all(node is not None and node.get("clickable") == "true" for node in nodes), "Partner not clickable"
    bounds = [tuple(map(int, re.findall(r"-?\d+", n.get("bounds")))) for n in nodes]
    left, right = bounds
    check(0 <= left[0] < left[2] <= right[0] < right[2] <= 720
          and min(left[3], right[3]) - max(left[1], right[1]) >= 64
          and abs(left[1]-right[1]) <= 8 and max(left[3], right[3]) < 1440,
          "Rental left and perfume right, simultaneously visible and clickable")
    check(not any(n.get("resource-id", "").split("/")[-1].startswith("shop_product_")
                  for n in tree.iter("node")), "Company landing has no product results")
    return bounds


def query(text):
    tap_control("shop_search")
    shell("input", "text", text)
    time.sleep(.4)
    # Closing a real IME leaves the search route in place.
    if re.search(r"mInputShown=true|mIsInputViewShown=true", shell("dumpsys", "input_method")):
        back()


def test_catalog():
    sellers = [
        {"id": "qa1", "name": "Atlas Perfume", "categories": ["perfume"], "city": {"ru": "Аргун"}},
        {"id": "qa2", "name": "Atlas Market", "categories": ["gifts"], "city": {"ru": "Аргун"}},
        {"id": "qa3", "name": "Atlas Store", "categories": ["perfume"], "city": {"ru": "Грозный"}},
    ]
    offers = [("oud", "qa1", "perfume", 2500), ("large", "qa1", "perfume", 4500),
              ("cheap", "qa1", "perfume", 1000), ("gift", "qa2", "gifts", 2500),
              ("elsewhere", "qa3", "perfume", 2500)]
    return {"version": 1, "demo": False, "sellers": sellers,
            "categories": [{"id": "perfume", "names": {"ru": "Парфюм"}},
                           {"id": "gifts", "names": {"ru": "Подарки"}}],
            "products": [{"id": pid, "seller": sid, "category": category, "price": price,
                          "title": {"ru": "Atlas " + pid}, "currency": "RUB"}
                         for pid, sid, category, price in offers]}


def price_field(tag, value):
    tap_control(tag)
    shell("input", "text", str(value))
    if re.search(r"mInputShown=true|mIsInputViewShown=true", shell("dumpsys", "input_method")):
        back()


def verify_filters():
    # Keep test data isolated from the product and from the public screenshots.
    shell("svc", "wifi", "disable")
    shell("svc", "data", "disable")
    put_catalog(test_catalog())
    start_shop()
    locate_control("shop_seller_qa1")
    tap_control("shop_open_search")
    wait_tag("shop_search_prompt")
    query("Atlas")
    tap_control("shop_filters")
    tap_control("shop_category_perfume")
    tap_control("shop_city_Аргун")
    price_field("shop_price_min", 1900)
    price_field("shop_price_max", 300)
    bound=locate_control("shop_apply_filters")
    check(bound.get("enabled")=="false","Cannot apply a reversed interval")
    shot("07-reversed")
    tap_control("shop_price_max")
    shell("input", "keyevent", "KEYCODE_MOVE_END")
    shell("input", "text", "0")
    if re.search(r"mInputShown=true|mIsInputViewShown=true", shell("dumpsys", "input_method")):
        back()
    tap_control("shop_apply_filters")
    result = wait_tag("shop_product_oud")
    ids = {n.get("resource-id", "").split("/")[-1] for n in result.iter("node")}
    check(ids.intersection({"shop_product_oud", "shop_product_large", "shop_product_cheap",
                            "shop_product_gift", "shop_product_elsewhere"}) == {"shop_product_oud"},
          "Query, category, city and both price bounds isolate the one matching offer")
    shot("07-price")
    tap_control("shop_product_oud")
    check(text_visible(ui(), "Atlas oud"), "Filtered product detail opens")
    back()
    wait_tag("shop_product_oud")
    tap_control("shop_clear_search")
    wait_tag("shop_product_oud")
    query("zzzznothing")
    wait_tag("shop_empty")
    tap_control("shop_clear_search")
    wait_tag("shop_product_oud")
    tap_control("shop_filters")
    tap_control("shop_reset_filters")
    if find_control(ui(), "shop_apply_filters") is not None:
        tap_control("shop_apply_filters")
    wait_tag("shop_search_prompt")
    tap_control("shop_search_mode_companies")
    query("Market")
    wait_tag("shop_seller_qa2")
    shot("07-company")
    tap_control("shop_seller_qa2")
    check(text_visible(ui(), "Atlas Market"), "Company search and seller detail work")
    REPORT["checks"].append("Back restored query; filtered search without text, no results and reset verified")


def empty():
    return dict(test_catalog(),sellers=[],products=[],seller_bot="NoSendQaBot",seller_portal="https://storage.yandexcloud.net/zikrtime-shop/seller.html")

def matrix(n):
    x=empty()
    for i in range(n):
        seller=dict(id=[PERFUME,RENTAL][i] if i<2 else "qa"+str(i),partner=i<3,
                    city={"ru":"Грозный"},categories=["perfume"],name=["Perfume QA","Rental QA"][i] if i<2 else "Store "+str(i))
        if i==0:
            seller.update(name="Очень длинное тестовое название магазина парфюмерии и благовоний",website="https://example.invalid",logo="asset:qa/nonexistent-logo.webp",promo_until=4102444800)
        if i==1:
            seller.update(address="Test location",telegram="TestFixture",phone="+70000000000",whatsapp="70000000000",instagram="TestFixture",website="https://example.invalid",description={"ru":"Тестовый прокат"})
            seller["offers"]=[dict(id="o"+str(j),title="Акция "+str(j),conditions="Тестовые условия",valid_until="2000-01-01" if not j else "2099-12-30") for j in range(4)]
            for j in range(4):
                x["products"].append(dict(id="p"+str(j),seller=RENTAL,category="perfume",price=900,old_price=(1000 if j<3 else None),title={"ru":"Товар "+str(j)},images=["asset:qa/no-photo.webp","asset:guide/ru/shop-1.webp"]))
        x["sellers"].append(seller)
    return x

def verify_empty():
    put_catalog(empty())
    start_shop()
    check(text_visible(wait_tag("shop_empty"),"Каталог пока пуст"),"Valid catalog with no companies")
    shot("00-empty")
    tap_control("shop_merchant")
    check(text_visible(wait_tag("shop_seller_portal"),"бесплатно"),"Free terms and seller portal visible")
    shot("00-merchant")
    back()

def verify_one():
    put_catalog(matrix(1));start_shop()
    one=wait_tag("shop_partner_"+PERFUME)
    check(find_control(one,"shop_partner_"+RENTAL) is None,"Only one partner offered")
    shot("01-single")
    tap_control("shop_partner_"+PERFUME)
    shot("01-single-seller")
    tree=ui()
    print("WEBSITE ONLY UI",text_visible(tree,"Контакты скоро появятся"),text_visible(tree,"example.invalid"),flush=True)
    if os.getenv("AFTER")=="1":
        check(text_visible(tree,"example.invalid") and not text_visible(tree,"Контакты скоро появятся"),"Website available for seller without other contacts")
    back()

def verify_two():
    for density in [320,360]:
        shell("wm","density",density)
        put_catalog(matrix(2))
        start_shop()
        REPORT["partner_bounds_"+str(density)]=partner_pair()
        shot("02-pair-"+str(density))
    shell("settings","put","system","font_scale","1.45")
    time.sleep(2)
    start_shop()
    locate_control("shop_partner_"+PERFUME)
    shot("02-large")
    tap_control("shop_partner_"+PERFUME)
    shot("02-large-detail")
    shell("settings","put","system","font_scale","1.0")
    shell("wm","density",320)
    time.sleep(2)

def verify_n():
    put_catalog(matrix(17));start_shop()
    partner_pair()
    locate_control("shop_partner_qa2")
    tap_control("Показать ещё компании","text")
    shot("17-load")
    ids=set()
    for i in range(18):
        t=ui()
        ids.update(z.get("resource-id") for z in t.iter("node") if z.get("resource-id","").startswith("shop_seller_qa"))
        if find_control(t,"shop_open_search") is not None:break
        shell("input","swipe",140,382,140,894,520)
    print("NORMAL SELLERS REACHED",sorted(ids),flush=True)
    check(len(ids)==14,"All fourteen regular companies reachable after Show more")

def detail():
    put_catalog(matrix(2));start_shop()
    tap_control("shop_partner_"+RENTAL)
    tree=wait_tag("shop_offer_o1")
    check(find_control(tree,"shop_offer_o0") is None,"Expired offer omitted")
    shot("03-offers")
    tap_control("shop_more_offers")
    locate_control("shop_offer_o3")
    tap_control("shop_more_discounts")
    locate_control("shop_discount_p2")
    shot("03-reductions")
    tap_control("shop_discount_p2")
    shot("03-product")
    locate_control("shop_image_1")
    check(text_visible(ui(),"10%"),"Discount displayed on tested product")
    if os.getenv("AFTER")=="1":
        locate_control("shop_photo_retry")
        tap_control("shop_photo_retry")
        wait_tag("shop_photo_retry")
        check(True,"Photo retry remains available after failing a second time")
        tap_control("shop_image_1")
        shot("03-product-2")
        check(find_control(ui(),"shop_image_1").get("selected")=="true","Secondary image changes the full product view")
        check(find_control(ui(),"shop_photo_retry") is None,"Second image loaded after failed first photo")
        tap_control("shop_image_0")
        check(find_control(ui(),"shop_image_0").get("selected")=="true","Missing image fallback reversible")
    back()
    for name in ("Написать в Telegram","WhatsApp","Позвонить","Instagram","Маршрут"):
        locate_control(name,"text")
        check(True,"Visible synthetic contact "+name)
    shot("04-contacts")
    tap_control("Показать все (4)","text")
    locate_control("QA review 3","text")
    shot("04-reviews")
    tap_control("Оставить отзыв","text")
    check(find_control(ui(),"Отправить","text") is not None,"Review dialog present")
    tap_control("4 / 5","content-desc")
    node=locate_control("review_send")
    check(node.get("enabled")=="false","Debug send disabled even after selecting rating")
    locate_control("review_debug_disabled")
    shot("04-blocked")
    assert "reviews_sent" not in prefs()
    check(True,"No submitted status in preferences")
    back()

def no_network():
    d=empty()
    put_catalog(d)
    put_pref("shop_catalog_at","string","0")
    start_shop()
    tap_control("Попробовать снова","text")
    check(text_visible(ui(),"Попробовать снова"),"Retry remains possible while disconnected")
    shot("00-retry")

def catalog_from_browser():
    browser=json.loads(Path("seed/fixture.json").read_text())
    put_catalog(browser)
    put_pref("reviews_json","string",Path("seed/acceptance/reviews.json").read_text())
    start_shop()
    sid=browser["sellers"][0]["id"]
    pid=browser["products"][0]["id"]
    t=wait_tag("shop_partner_"+sid)
    check(text_visible(t,"Тестовая компания"),"Seller result from Chromium and backend dictionary")
    shot("05-browser")
    tap_control("shop_partner_"+sid)
    check(text_visible(ui(),"Особое предложение"),"Offer result from Chromium and backend")
    shot("05-offer")
    tap_control("shop_discount_"+pid)
    time.sleep(1)
    shot("05-gallery")
    locate_control("shop_image_full_0")
    check(text_visible(ui(),"Тестовый товар"),"Discounted seller product and its image slot reached")
    assert find_control(ui(),"shop_photo_retry") is None
    back()
    locate_control("Review <0>","text")
    shot("05-moderated")
    check(not text_visible(ui(),"Review <1>"),"Exactly the accepted review reached the mobile UI")

def cache_test():
    for mode in ("broken","recover","corrupt"):
        put_catalog(matrix(2))
        put_pref("fixture_mode","string",mode)
        put_pref("fixture_body","string",json.dumps(matrix(1),ensure_ascii=False))
        if mode=="corrupt":
            put_pref("shop_catalog","string","{")
            put_pref("shop_catalog_etag","string","stale")
        else:put_pref("shop_catalog_at","string",str(int(time.time()*1000)+3600000))
        start_shop()
        if mode=="corrupt":
            wait_tag("shop_partner_"+PERFUME)
            check(prefs()["shop_catalog_etag"]=="replacement","Invalid local body cannot keep its ETag or skip refresh")
        elif mode=="broken":
            wait_tag("shop_retry")
            check(len(json.loads(prefs()["shop_catalog"])["sellers"])==2,"Future cache refreshed and partial response rejected")
            shot("06-partial")
        else:
            tap_control("shop_retry")
            time.sleep(2)
            check(prefs()["shop_catalog_etag"]=="catalog-recovered" and len(json.loads(prefs()["shop_catalog"])["sellers"])==1,"Retry delivered slow replacement")
            shot("06-recovered")

def init():
    assert "1" in (shell("getprop","ro.kernel.qemu")+shell("getprop","ro.boot.qemu"))
    for name in ["wifi","data"]:shell("svc",name,"disable")
    shell("wm","size","720x1440")
    shell("wm","density",320)
    shell("cmd","uimode","night","yes")
    shell("input","keyevent","KEYCODE_WAKEUP")
    shell("wm","dismiss-keyguard")
    assert os.getenv("AFTER")=="1"
    assert Path("guarded.sha").read_text().strip()==hashlib.sha256(Path("debug.apk").read_bytes()).hexdigest()
    adb("install","-r","debug.apk")
    assert "android.permission.INTERNET" not in shell("dumpsys","package",PKG)
    check(True,"No INTERNET permission in installed package")
    shell("cmd","locale","set-app-locales",PKG,"--user",0,"--locales","ru")
    start_shop()
    wait_tag("shop_empty")
    shell("logcat","-c")

init()
errors={}
for scenario in [catalog_from_browser,cache_test,verify_empty,verify_one,verify_two,verify_n,detail,verify_filters,no_network]:
    try:
        scenario()
        print("OK",scenario.__name__,flush=True)
    except Exception as exc:
        errors[scenario.__name__]=str(exc)
        traceback.print_exc()
        try:
            shot("failure-"+scenario.__name__)
            print("TREE",[(n.get("resource-id"),n.get("text"),n.get("content-desc")) for n in ui().iter("node") if n.get("resource-id") or n.get("text") or n.get("content-desc")][:54],flush=True)
        except Exception:
            pass
    finally:
        shell("settings","put","system","font_scale","1.0")
        shell("wm","density",320)
        REPORT.update(errors=errors)
        (MEDIA/"verification.json").write_text(json.dumps(REPORT,ensure_ascii=False,indent=2))
(MEDIA/"crashes.txt").write_text(shell("logcat","-b","crash","-d"))
assert not errors,errors
