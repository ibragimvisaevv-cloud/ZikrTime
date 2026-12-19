"""Offline seller acceptance. Only mock object storage and in-memory Telegram outbox."""
import contextlib
import json
import os
from pathlib import Path
import socket
import sys
import time
from unittest.mock import patch

os.environ["BOT_TOKEN"] = "123:TEST"
for key in ("LISTING_FEE_ENABLED", "S3_KEY_ID", "S3_SECRET", "ROBOKASSA_ENABLED", "TBANK_ENABLED"):
    os.environ.pop(key, None)
import index
import miniapi


class Bucket:
    def __init__(self):
        self.files, self.tags, self.revision = {}, {}, 0
        self.fail_once = None

    def get(self, key):
        return self.files.get(key)

    def get_tagged(self, key):
        return self.files.get(key), self.tags.get(key)

    def put(self, key, data, content_type, cache="no-cache", encoding=None, if_match=None, if_none_match=False):
        if self.fail_once == key:
            self.fail_once = None
            raise OSError("QA temporary outage for " + key)
        if (if_match and self.tags.get(key) != if_match) or (if_none_match and key in self.files):
            raise index.Conflict(key)
        self.revision += 1
        self.files[key], self.tags[key] = data, str(self.revision)

    def delete(self, key):
        self.files.pop(key, None)

    def list(self, prefix, limit=50):
        return [k for k in self.files if k.startswith(prefix)][:limit]


class Isolated:
    def __init__(self):
        self.public, self.private = Bucket(), Bucket()
        self.put_db(dict(owner=1, admins=[1], bot_username="StoreFixture", sellers={}))

    def put_db(self, obj):
        self.private.put(index.DB_KEY, json.dumps(obj).encode(), "application/json")

    def get_db(self):
        return json.loads(self.private.files[index.DB_KEY])

    def catalog(self):
        return json.loads(self.public.files.get("catalog.json", b'{"sellers":[],"products":[]}'))

    def bot(self):
        return index.Bot(self.public, index.OutboxTelegram(), index.BOT_TOKEN, data=self.private)

    def call(self, uid, action, **args):
        actor = dict(id=uid, first_name="Fixture", username="fakeuser" + str(uid))
        with patch.object(miniapi, "check_init_data", return_value=actor), \
             patch.object(index, "make_storage", side_effect=lambda token, bucket: self.private if bucket == index.DATA_BUCKET else self.public), \
             patch.object(socket.socket, "connect", side_effect=AssertionError("network disabled")), \
             contextlib.redirect_stdout(sys.stderr):
            resp = miniapi.handler(dict(httpMethod="POST", body=json.dumps(dict(args, action=action))), None)
            return resp["statusCode"], json.loads(resp["body"])


if __name__ == "__main__":
    env = Isolated()
    for line in sys.stdin:
        body = json.loads(line)
        user = body.pop("uid")
        action = body.pop("action")
        if action == "fixture_result":
            answer = (200, env.catalog())
        elif action == "fixture_reviews":
            target = "seller:" + env.catalog()["sellers"][0]["id"]
            for i in range(2):
                review = dict(target=target,rating=5-i,device="fixture"+str(i),text="Review <"+str(i)+">")
                env.private.put(index.REVIEW_PREFIX+str(i)+".json",json.dumps(review).encode(),"application/json")
            bot = env.bot()
            bot.collect_reviews()
            bot.save()
            answer = (200, {"pending":len(bot.db["reviews_pending"])})
        elif action == "fixture_published":
            answer = (200, json.loads(env.public.files["reviews.json"]))
        elif action == "fixture_photos":
            import base64
            answer = (200, {k:base64.b64encode(v).decode() for k,v in env.public.files.items() if k.startswith("img/")})
        else:
            if body.pop("simulate_failure", False):
                env.public.fail_once = "catalog.json"
            answer = env.call(user, action, **body)
        print(json.dumps(answer), flush=True)
