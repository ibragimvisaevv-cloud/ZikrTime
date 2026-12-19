"""Use only synthetic profiles. Run python shop-bot/test_catalog_delivery.py."""
import json
import os
import unittest
from unittest.mock import patch
import index
from store_fixture import Isolated


class Delivery(unittest.TestCase):
    def setUp(self):
        self.env = Isolated()
        self.card = dict(name="QA Rental", city="Грозный", category="auto")
        self.request = "create-company-qa-001"

    def create(self, uid=1, **fields):
        return self.env.call(uid, "seller_save", fields=dict(self.card, **fields), request_id=self.request)

    def test_company_retry_after_failed_public_copy(self):
        self.env.public.fail_once = "catalog.json"
        self.assertEqual(self.create()[0], 500)
        self.assertEqual(len(self.env.get_db()["sellers"]), 1)
        self.assertEqual(len(self.env.catalog()["sellers"]), 0)
        code, result = self.create()
        self.assertEqual(code, 200)
        self.assertEqual([x["id"] for x in self.env.catalog()["sellers"]], [result["seller"]["id"]])
        self.assertFalse(self.env.get_db().get("catalog_publish_pending"))

    def test_single_pending_registration_and_notification_per_person(self):
        for uid in (2, 2, 3, 3):
            self.assertEqual(self.create(uid)[0], 200)
        self.assertEqual(len(self.env.get_db()["sellers"]), 2)
        self.assertEqual(len(self.env.get_db()["outbox"]), 2)
        self.assertEqual(self.env.catalog()["sellers"], [])

    def test_product_retry_and_delayed_create_after_delete(self):
        sid = self.create()[1]["seller"]["id"]
        request = dict(sid=sid, request_id="create-product-qa-001", fields=dict(title="Товар", price="900", old_price="1000"))
        self.env.public.fail_once = "catalog.json"
        self.assertEqual(self.env.call(1, "product_save", **request)[0], 500)
        code, body = self.env.call(1, "product_save", **request)
        self.assertEqual(code, 200)
        self.assertEqual(len(body["seller"]["products"]), 1)
        self.assertEqual(len(self.env.catalog()["products"]), 1)
        product = self.env.catalog()["products"][0]
        self.assertNotIn("request_id", product)
        self.assertEqual(self.env.call(1, "product_delete", sid=sid, pid=product["id"])[0], 200)
        self.assertEqual(self.env.call(1, "product_save", **request)[0], 409)
        self.assertEqual(self.env.catalog()["products"], [])

    def test_replayed_seller_must_not_overwrite_new_fields(self):
        original = self.create()[1]["seller"]
        self.assertEqual(self.create(name="Изменено")[0], 409)
        self.assertEqual(len(self.env.catalog()["sellers"]), 1)
        self.assertEqual(self.env.catalog()["sellers"][0]["name"], original["name"])
        self.assertEqual(self.env.call(1, "seller_delete", sid=original["id"])[0], 200)
        self.assertEqual(self.create()[0], 409)
        self.assertEqual(self.env.catalog()["sellers"], [])

    def test_no_delivery_leak_across_users_or_actions(self):
        sid = self.create()[1]["seller"]["id"]
        self.assertEqual(self.env.call(2, "product_save", sid=sid, request_id=self.request, fields=dict(title="QA product"))[0],404)
        self.assertEqual(self.env.call(1, "product_save", sid=sid, request_id=self.request, fields=dict(title="QA product"))[0],200)
        self.assertEqual(self.create(2)[0],200)
        self.assertEqual(len(self.env.catalog()["sellers"]), 1)
        self.assertNotIn(self.request, json.dumps(self.env.catalog()))

    def test_free_listing_unblocked_with_pending_order_in_db(self):
        sid = self.create()[1]["seller"]["id"]
        db = self.env.get_db()
        db["sellers"][sid].update(status="awaiting_payment", listing_fee="due")
        db["shop_orders"]={"pending-qa":{"id":"pending-qa","sid":sid,"uid":1,"kind":"listing","state":"waiting","days":0,"amount":20000,"created":1,"expires":4102444800}}
        self.env.put_db(db)
        self.env.public.files.pop("catalog.json")
        with patch.dict(os.environ, {"LISTING_FEE_ENABLED":"false"}):
            self.assertEqual(self.env.call(1,"me")[0], 200)
        changed = self.env.get_db()
        self.assertEqual(changed["sellers"][sid]["status"],"approved")
        self.assertEqual(changed["sellers"][sid]["listing_fee"],"waived")
        self.assertEqual(changed["shop_orders"],db["shop_orders"])
        self.assertEqual(self.env.catalog()["sellers"][0]["id"],sid)

    def test_review_upload_retry_moderated_once(self):
        sid = self.create()[1]["seller"]["id"]
        target = "seller:" + sid
        data = json.dumps(dict(target=target,rating=5,device="fixture",request_id="review-qa-000001",text="Тест")).encode()
        for i in range(2):
            self.env.private.put(index.REVIEW_PREFIX+str(i)+".json",data,"application/json")
        bot = self.env.bot()
        self.assertEqual(bot.collect_reviews(), 1)
        rid = next(iter(bot.db["reviews_pending"]))
        bot.moderate_review(1,"ok",rid)
        bot.save()
        self.env.private.put(index.REVIEW_PREFIX+"again.json",data,"application/json")
        self.assertEqual(self.env.bot().collect_reviews(), 0)
        published = self.env.public.files["reviews.json"]
        self.assertEqual(json.loads(published)["reviews"][target]["n"], 1)
        self.assertNotIn(b"review-qa-000001", published)

    def test_failed_moderation_publication_recovers_on_next_save(self):
        sid = self.create()[1]["seller"]["id"]
        target = "seller:" + sid
        self.env.private.put(index.REVIEW_PREFIX+"r.json",json.dumps(dict(target=target,rating=5,device="fixture")).encode(),"application/json")
        bot = self.env.bot()
        self.assertEqual(bot.collect_reviews(),1)
        rid = next(iter(bot.db["reviews_pending"]))
        bot.moderate_review(1,"ok",rid)
        self.env.public.fail_once="reviews.json"
        with self.assertRaises(OSError):
            bot.save()
        self.assertEqual(len(self.env.get_db()["reviews"][target]),1)
        self.env.bot().save()
        self.assertTrue("reviews.json" in self.env.public.files)
        self.assertEqual(json.loads(self.env.public.files["reviews.json"])["reviews"][target]["n"],1)

    def test_seller_moderation_and_visibility_update_visible_reviews(self):
        sid = self.create()[1]["seller"]["id"]
        target = "seller:" + sid
        data = json.dumps(dict(target=target, rating=5, device="fixture", text="Тест")).encode()
        self.env.private.put(index.REVIEW_PREFIX+"one.json", data, "application/json")
        bot = self.env.bot()
        self.assertEqual(bot.collect_reviews(), 1)
        rid = next(iter(bot.db["reviews_pending"]))
        bot.moderate_review(1, "ok", rid)
        bot.save()
        for action, args, expected in (
                ("seller_visibility", {"visible": False}, False),
                ("seller_visibility", {"visible": True}, True),
                ("mod_seller", {"do": "hide"}, False),
                ("mod_seller", {"do": "ok"}, True),
                ("seller_delete", {}, False)):
            self.assertEqual(self.env.call(1, action, sid=sid, **args)[0], 200)
            active = json.loads(self.env.public.files["reviews.json"])["reviews"]
            self.assertEqual(target in active, expected, action)
            self.assertEqual(bool(self.env.catalog()["sellers"]), expected, action)

    def test_only_review_fields_needed_for_moderation(self):
        sid = self.create()[1]["seller"]["id"]
        data = json.dumps(dict(target="seller:" + sid, rating=4, device="fixture", text="Тест")).encode()
        self.env.private.put(index.REVIEW_PREFIX+"one.json", data, "application/json")
        bot = self.env.bot()
        self.assertEqual(bot.collect_reviews(), 1)
        bot.save()
        item = self.env.call(1, "me")[1]["moderation"]["reviews"][0]
        self.assertEqual(item["r"], 4)
        self.assertNotIn("device", item)
        self.assertNotIn("request_id", item)

    def test_invalid_input_is_a_form_error(self):
        for fields in ([], "bad", {"name":"Fixture","city":"Грозный","category":[]}, {"name":"Fixture","city":"Грозный","description":"Д"*601}):
            self.assertEqual(self.env.call(1,"seller_save",fields=fields)[0],400)
        sid = self.create()[1]["seller"]["id"]
        for fields in ("bad", dict(title="Тест",images=77), dict(title="Тест",images=[""]*6)):
            self.assertEqual(self.env.call(1,"product_save",sid=sid,fields=fields)[0],400)

if __name__ == "__main__":
    unittest.main(verbosity=2)
