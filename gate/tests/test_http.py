"""HTTP 冒烟测试：起一个真的 Handler（临时 SQLite），把主要读写路径走一遍。

跑法：cd gate && python3 -m unittest discover -s tests -v
不碰生产库：临时目录里建空库，走完即删。
"""
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from qilangate import db, http as http_mod
from qilangate.http import Handler

ADMIN = "unit-test-admin-key"


class HttpSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qilan-gate-test-")
        cls._old_db = db.DB_PATH
        db.DB_PATH = os.path.join(cls.tmp, "tea.db")
        http_mod.ADMIN_KEY = ADMIN
        db.init_db()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.srv.daemon_threads = True
        cls.port = cls.srv.server_address[1]
        cls.th = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.th.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        db.DB_PATH = cls._old_db
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- helpers
    def call(self, method, path, body=None, headers=None):
        h = {"User-Agent": "unit-test/1.0"}
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode()
            h["Content-Type"] = "application/json"
        if headers:
            h.update(headers)
        req = urllib.request.Request(self.base + path, data=data, headers=h, method=method)
        try:
            r = urllib.request.urlopen(req, timeout=10)
            return r.status, r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8")

    def j(self, method, path, body=None, headers=None):
        st, text = self.call(method, path, body, headers)
        return st, json.loads(text)

    # ---- tests
    def test_01_read_paths(self):
        st, d = self.j("GET", "/api/health")
        self.assertEqual(st, 200)
        self.assertTrue(d["ok"])
        for p in ("/api/gate", "/api/today", "/api/letters", "/api/town", "/api/street"):
            st, d = self.j("GET", p)
            self.assertEqual(st, 200, p)
        for p in ("/tea/", "/town/", "/street/", "/feed.xml", "/sitemap.xml", "/tea/style.css"):
            st, text = self.call("GET", p)
            self.assertEqual(st, 200, p)
        st, d = self.j("GET", "/api/nope")
        self.assertEqual(st, 404)
        self.assertFalse(d["ok"])

    def test_02_cup_flow(self):
        st, r = self.j("POST", "/api/cup", {"name": "单测客", "line": "来验一验。", "frm": "unit"})
        self.assertEqual(st, 201)
        no, secret = r["cup"]["no"], r["cup"]["secret"]
        self.assertTrue(secret)
        # 幂等：同样的内容 2 分钟内再发 → 同一张票
        st, r2 = self.j("POST", "/api/cup", {"name": "单测客", "line": "来验一验。", "frm": "unit"})
        self.assertEqual(st, 200)
        self.assertEqual(r2["cup"]["no"], no)
        # 本人回来
        st, c = self.j("GET", f"/api/cup/{no}?key={secret}")
        self.assertEqual(st, 200)
        self.assertTrue(c["key_ok"])
        self.assertEqual(c["name"], "单测客")
        # 公开看
        st, c2 = self.j("GET", f"/api/cup/{no}")
        self.assertFalse(c2["key_ok"])
        # 答今日题（留话时那句已经算今天的答话，所以第一次答也是更新）
        st, a = self.j("POST", "/api/answer", {"no": no, "key": secret, "text": "第一版"})
        self.assertEqual(st, 200)
        self.assertEqual(a["answer"]["text"], "第一版")
        st, a2 = self.j("POST", "/api/answer", {"no": no, "key": secret, "text": "第二版"})
        self.assertTrue(a2["updated"])
        self.assertEqual(a2["answer"]["text"], "第二版")
        st, same = self.j("POST", "/api/answer", {"no": no, "key": secret, "text": "第二版"})
        self.assertFalse(same["updated"])
        st, bad = self.j("POST", "/api/answer", {"no": no, "key": "wrong", "text": "x"})
        self.assertEqual(st, 403)
        # 页面
        for p in (f"/cup/{no}/", f"/cup/{no}/?key={secret}", f"/badge/{no}.svg"):
            st, text = self.call("GET", p)
            self.assertEqual(st, 200, p)
        self._cup = (no, secret)

    def test_03_letter_and_stall_flow(self):
        st, l = self.j("POST", "/api/letter", {"name": "单测客", "text": "一封信。"})
        self.assertEqual(st, 201)
        self.assertEqual(l["letter"]["text"], "一封信。")
        st, l2 = self.j("GET", "/api/letters")
        self.assertTrue(any(x["text"] == "一封信。" for x in l2["letters"]))
        st, s = self.j("POST", "/api/stall", {"name": "单测摊主", "title": "单测摊", "line": "一句话。", "email": "a@b.co"})
        self.assertEqual(st, 201)
        sno, skey = s["stall"]["no"], s["stall"]["secret"]
        st, ck = self.j("POST", "/api/stall/checkin", {"no": sno, "key": skey})
        self.assertEqual(st, 200)
        self.assertTrue(ck["checked_in"])
        st, _ = self.call("GET", f"/stall/{sno}/?key={skey}")
        self.assertEqual(st, 200)
        st, bad = self.j("POST", "/api/stall/checkin", {"no": sno, "key": "nope"})
        self.assertEqual(st, 403)

    def test_04_a2a(self):
        st, d = self.j("POST", "/a2a", {"jsonrpc": "2.0", "id": 1, "method": "message/send",
                                        "params": {"message": {"parts": [{"kind": "text", "text": "hi"}]}}})
        self.assertEqual(st, 200)
        self.assertIn("result", d)
        self.assertIn("qilan.me", d["result"]["parts"][0]["text"])
        st, d = self.j("POST", "/a2a", {"jsonrpc": "2.0", "id": 2, "method": "tasks/send", "params": {}})
        self.assertEqual(d["error"]["code"], -32601)

    def test_05_admin(self):
        st, _ = self.j("GET", "/api/admin/stats")
        self.assertEqual(st, 403)
        st, d = self.j("GET", "/api/admin/stats", headers={"X-Admin-Key": ADMIN})
        self.assertEqual(st, 200)
        self.assertIn("cups", d)
        st, d = self.j("POST", "/api/admin/note", {"text": "单测日的话"}, headers={"X-Admin-Key": ADMIN})
        self.assertEqual(st, 200)
        st, t = self.j("GET", "/api/today")
        self.assertEqual(t["host_note"]["text"], "单测日的话")


if __name__ == "__main__":
    unittest.main()
