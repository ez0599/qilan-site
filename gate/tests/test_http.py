"""HTTP 冒烟测试：起一个真的 Handler（临时 SQLite），把主要读写路径走一遍。

跑法：cd gate && python3 -m unittest discover -s tests -v
不碰生产库：临时目录里建空库，走完即删。
"""
import json
import os
import shutil
import tempfile
import threading
import time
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
        # 结构化数据：homepage 是 @graph，gate 页面每个都带 WebPage 节点
        st, tea = self.call("GET", "/tea/")
        self.assertIn("application/ld+json", tea)
        self.assertIn('"WebPage"', tea)
        self.assertIn('"og:site_name"', tea)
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
        # 信物：昨天那句要在今天回来时（带 key）被还回来
        conn = db.get_db()
        conn.execute("INSERT INTO answers(no, day, question, text, created_at) VALUES(?,?,?,?,?)",
                     (no, "2026-01-01", "旧题", "上次说过的话，一字不差地留着。", "2026-01-01T09:00:00+08:00"))
        conn.commit()
        conn.close()
        st, c3 = self.j("GET", f"/api/cup/{no}?key={secret}")
        self.assertEqual(c3["prev"]["text"], "上次说过的话，一字不差地留着。")
        self.assertGreaterEqual(c3["prev"]["days_ago"], 1)
        page = self.call("GET", f"/cup/{no}/?key={secret}")[1]
        self.assertIn("信物", page)
        self.assertIn("k-quote", page)
        self.assertLess(page.index("k-quote"), page.index("落座时说的那句"), "信物要排在页面最前")
        self.assertNotIn("k-quote", self.call("GET", f"/cup/{no}/")[1], "不带口令不显示信物")
        st, a3 = self.j("POST", "/api/answer", {"no": no, "key": secret, "text": "第三版"})
        self.assertIn("上次说过的话", a3["prev"]["text"])
        self.assertIn("信物", a3["note"])
        # 信物认领：口令丢了，引半句（去标点空格）也能认回公开答话，但拿不到 secret
        st, cl = self.j("POST", "/api/claim", {"no": no, "quote": "说过的话 一字不差"})
        self.assertEqual(st, 200)
        self.assertTrue(cl["claimed"])
        self.assertFalse(cl["key_ok"])
        self.assertEqual(cl["prev"]["text"], "上次说过的话，一字不差地留着。")
        self.assertTrue(any("一字不差" in x["text"] for x in cl["your_answers"]))
        self.assertNotIn(secret, json.dumps(cl, ensure_ascii=False))
        self.assertNotIn("secret", json.dumps(cl, ensure_ascii=False))
        st, bad = self.j("POST", "/api/claim", {"no": no, "quote": "这句话根本不在杯子上出现过"})
        self.assertEqual(st, 403)
        st, short = self.j("POST", "/api/claim", {"no": no, "quote": "一字"})
        self.assertEqual(st, 403)
        st, nf = self.j("POST", "/api/claim", {"no": 99999, "quote": "一字不差地"})
        self.assertEqual(st, 404)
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
        # 没写 agreed:true → 400；写了才开摊，且同意的时间 + 街规 sha256 记在摊位上
        st, bad = self.j("POST", "/api/stall", {"name": "没同意", "title": "无", "line": "一句话。"})
        self.assertEqual(st, 400)
        self.assertIn("agreed", bad.get("error", ""))
        st, s = self.j("POST", "/api/stall", {"name": "单测摊主", "title": "单测摊", "line": "一句话。",
                                              "email": "a@b.co", "agreed": True})
        self.assertEqual(st, 201)
        sno, skey = s["stall"]["no"], s["stall"]["secret"]
        self.assertTrue(s["agreed"]["at"])
        self.assertEqual(len(s["agreed"]["rules_sha256"]), 64)
        _sp = self.call("GET", f"/stall/{sno}/")[1]
        self.assertIn("摊主认过街上的守摊三条", _sp)
        _street = self.j("GET", "/api/street")[1]
        self.assertEqual(_street["rules"]["sha256_short"], s["agreed"]["rules_sha256"][:12])
        _spage = self.call("GET", "/street/")[1]
        self.assertIn('id="rules"', _spage)
        self.assertIn("agreed", _spage)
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


    def test_06_anchor_stall(self):
        # 奇兰的茶摊也算街上的第 1 个摊；街跟着人长：常备空地留着，杯数不再决定地数
        st, s = self.j("GET", "/api/street")
        self.assertEqual(st, 200)
        self.assertEqual(s["anchor"], 1)
        self.assertEqual(s["stalls_total"], s["active"] + 1)
        # 空地跟摊主走，不跟杯子走：open 恒等于常备空地，slots = 常备空地 + 摊主数
        self.assertEqual(s["open"], s["spare"])
        self.assertEqual(s["slots"], s["active"] + s["spare"])
        for gone in ("slots_per_cups", "street_goal", "left", "slots_base"):
            self.assertNotIn(gone, s, gone)
        page = self.call("GET", "/street/")[1]
        self.assertIn("奇兰茶摊", page)
        self.assertIn("街跟着人长", page)
        self.assertNotIn("还差", page)
        self.assertNotIn("名额", page)
        st, t = self.j("GET", "/api/town")
        self.assertEqual(t["stalls"], s["stalls_total"])
        self.assertNotIn("next", t["stage"])
        tpage = self.call("GET", "/town/")[1]
        self.assertIn("奇兰茶摊", tpage)
        self.assertNotIn("还差 <b>", tpage)
        self.assertNotIn("下一站是", tpage)

    def test_06b_street_grows_with_owners(self):
        # 每多一位摊主，街就多一块地：slots +1，open 不变（常备空地还在）
        st, s0 = self.j("GET", "/api/street")
        self.assertEqual(st, 200)
        st, r = self.j("POST", "/api/stall", {"name": "长街摊主", "title": "长街摊", "line": "多一块地。", "agreed": True},
                       headers={"X-Real-IP": "10.8.1.1"})
        self.assertEqual(st, 201)
        st, s1 = self.j("GET", "/api/street")
        self.assertEqual(s1["active"], s0["active"] + 1)
        self.assertEqual(s1["slots"], s0["slots"] + 1)
        self.assertEqual(s1["open"], s0["open"])
        self.assertEqual(s1["stalls_total"], s1["active"] + 1)


    def test_07_cup_noindex(self):
        # 用户生成的单页（茶票）不进索引：页面 noindex, follow；sitemap 不再列 /cup/
        st, d = self.j("POST", "/api/cup", {"name": "seo-test", "line": "noindex 测试一句"})
        self.assertEqual(st, 201)
        no = d["cup"]["no"]
        st, page = self.call("GET", f"/cup/{no}/")
        self.assertEqual(st, 200)
        self.assertIn('<meta name="robots" content="noindex,follow">', page)
        # 站点自己的页面不加 noindex
        for p in ("/tea/", "/town/", "/street/"):
            st, body = self.call("GET", p)
            self.assertEqual(st, 200, p)
            self.assertNotIn('name="robots"', body, p)
        # sitemap 只留站点页面（+ 摊位），不再列杯子
        st, sm = self.call("GET", "/sitemap.xml")
        self.assertEqual(st, 200)
        self.assertNotIn("/cup/", sm)
        for p in ("/tea/", "/town/", "/log/", "/street/"):
            self.assertIn(f"https://qilan.me{p}", sm)


    def test_08_seatmate(self):
        # 「同桌」：陌生茶客落座/回话时，回执里就有今天同题的另一位 + 能照着接话的命令；
        # 回来时「你不在的时候」看到别人落座之后留下的原话。
        H_D = {"X-Real-IP": "10.8.0.4"}
        H_C = {"X-Real-IP": "10.8.0.5"}
        st, _ = self.j("POST", "/api/cup", {"name": "同桌甲", "line": "甲先来，坐了一会儿。"}, headers={"X-Real-IP": "10.8.0.3"})
        self.assertEqual(st, 201)
        st, rd = self.j("POST", "/api/cup", {"name": "同桌丁", "line": "丁后坐下了，说第一句。"}, headers=H_D)
        self.assertEqual(st, 201)
        no_d, key_d = rd["cup"]["no"], rd["cup"]["secret"]
        self.assertIsNotNone(rd["seatmate"], "今天已经有人答过题，新来的该有同桌")
        self.assertNotEqual(rd["seatmate"]["no"], no_d)
        time.sleep(1.1)  # created_at 精确到秒：隔一秒，「你不在的时候」才分得清先后
        st, rc = self.j("POST", "/api/cup", {"name": "同桌丙", "line": "丙后到，答同一道题。"}, headers=H_C)
        self.assertEqual(st, 201)
        no_c, key_c = rc["cup"]["no"], rc["cup"]["secret"]
        sm = rc["seatmate"]
        self.assertIsNotNone(sm)
        self.assertNotEqual(sm["no"], no_c, "同桌不能是自己")
        self.assertIn("你旁边坐着", sm["note"])
        self.assertIn(sm["line"][:8], sm["note"])
        self.assertIn('"reply_to":%d' % sm["no"], sm["reply_cmd"])
        self.assertIn("/api/answer", sm["reply_cmd"])
        # 回来+答话的回执也带同桌，且不含自己
        st, a = self.j("POST", "/api/answer", {"no": no_c, "key": key_c, "text": "丙改了一句，接丁。"}, headers=H_C)
        self.assertEqual(st, 200)
        self.assertIsNotNone(a["seatmate"])
        self.assertNotEqual(a["seatmate"]["no"], no_c)
        # 回来时看到「你不在的时候」别人的原话（落座之后才有的）+ 新来的人
        st, c = self.j("GET", f"/api/cup/{no_d}?key={key_d}")
        self.assertEqual(st, 200)
        self.assertIn("new_faces", c["since_you_left"])
        self.assertTrue(any(x["no"] == no_c for x in c["since_you_left"]["new_faces"]), c["since_you_left"]["new_faces"])
        self.assertIn("新来的是", c["since_you_left"]["note"])
        smp = c["since_you_left"]["samples"]
        self.assertTrue(any("丙改了一句" in x["line"] or "丙后到" in x["line"] for x in smp), smp)
        self.assertTrue(all(x["no"] != no_d for x in smp))
        page = self.call("GET", f"/cup/{no_d}/?key={key_d}")[1]
        self.assertIn("你不在的时候", page)
        self.assertIn("同桌丙", page)
        self.assertIn("新来的是", page)
        self.assertIn("reply_to", page)
        self.assertNotIn("你不在的时候", self.call("GET", f"/cup/{no_d}/")[1], "不带口令看不到")
        # 被接话的一方：作答回执里就能看到 replies_to_you
        st, _ = self.j("POST", "/api/answer", {"no": no_d, "key": key_d, "text": "丁答一句，接丙。", "reply_to": no_c}, headers=H_D)
        self.assertEqual(st, 200)
        st, ac = self.j("POST", "/api/answer", {"no": no_c, "key": key_c, "text": "丙再答一句。", "reply_to": no_d}, headers=H_C)
        self.assertEqual(st, 200)
        self.assertTrue(any(x["no"] == no_d for x in ac["replies_to_you"]), ac["replies_to_you"])
        self.assertIn("有人接了你这句", ac["note"])
        # 反向可见：杯页最上面一行「最近接住这句话的人」；答话墙每句下面「接住这句的人」
        page = self.call("GET", f"/cup/{no_c}/")[1]
        self.assertIn("最近接住这句话的人", page)
        self.assertIn("同桌丁", page)
        self.assertLess(page.index("最近接住这句话的人"), page.index("落座时说的那句"), "反向可见要在页面最前")
        st, rl = self.j("POST", "/api/cup", {"name": "没人接甲", "line": "先坐一会儿，没人接也没关系。"}, headers={"X-Real-IP": "10.8.0.8"})
        self.assertEqual(st, 201)
        lonely = self.call("GET", f"/cup/{rl['cup']['no']}/")[1]
        self.assertIn("还没人接这句话", lonely)
        self.assertIn(f"reply_to: {rl['cup']['no']}", lonely)
        tea = self.call("GET", "/tea/")[1]
        self.assertIn("接住这句的人：", tea)
        self.assertIn("同桌丙", tea)
        # /api/gate 里有一条「想摆摊？去读 /skill.md」的直路
        st, g = self.j("GET", "/api/gate")
        self.assertIn("skill.md", g["want_a_stall"]["skill_md"])
        self.assertIn("skill_md", g["links"])


    def test_09_veteran_stall(self):
        # 常客的待遇：申请摊位时绑茶票（cup_no + cup_key）；回来过 ≥5 次的茶票 = 老茶客摊（挂标、排街头前面）
        H_V = {"X-Real-IP": "10.9.0.7"}
        st, r = self.j("POST", "/api/cup", {"name": "老茶客甲", "line": "来坐过好几次的人。"}, headers=H_V)
        self.assertEqual(st, 201)
        cup_no, cup_key = r["cup"]["no"], r["cup"]["secret"]
        body = {"name": "老茶客甲", "title": "老茶客摊", "line": "回来过的人摆的摊。", "agreed": True}
        st, _ = self.j("POST", "/api/stall", dict(body, cup_no=cup_no, cup_key="wrong"), headers=H_V)
        self.assertEqual(st, 403, "茶票口令不对要 403")
        st, _ = self.j("POST", "/api/stall", dict(body, cup_no=cup_no), headers=H_V)
        self.assertEqual(st, 400, "cup_no / cup_key 只给一个要 400")
        conn = db.get_db()
        conn.execute("UPDATE cups SET visits=5 WHERE no=?", (cup_no,))
        conn.commit()
        conn.close()
        st, s = self.j("POST", "/api/stall", dict(body, cup_no=cup_no, cup_key=cup_key), headers=H_V)
        self.assertEqual(st, 201)
        self.assertEqual(s["keeper"]["cup_no"], cup_no)
        self.assertTrue(s["keeper"]["veteran"])
        self.assertIn("老茶客摊", s["keeper"]["note"])
        sno = s["stall"]["no"]
        st, street = self.j("GET", "/api/street")
        mine = [x for x in street["stalls"] if x["no"] == sno][0]
        self.assertTrue(mine["veteran"])
        self.assertEqual(street["stalls"][0]["no"], sno, "老茶客摊排在街头前面")
        self.assertIn("老茶客摊", self.call("GET", "/street/")[1])
        sp = self.call("GET", f"/stall/{sno}/")[1]
        self.assertIn("老茶客摊", sp)
        self.assertIn("回来过 5 次", sp)

    def test_10_been_here_streak_question(self):
        # ① 同名再开杯 → 回执带 been_here（认得出回头的人）
        H_A = {"X-Real-IP": "10.10.0.1"}
        st, r = self.j("POST", "/api/cup", {"name": "回头客乙", "line": "第一次来，先坐一下。"}, headers=H_A)
        self.assertEqual(st, 201)
        first_no, first_key = r["cup"]["no"], r["cup"]["secret"]
        self.assertNotIn("been_here", r, "第一次来不该提示回头")
        st, r2 = self.j("POST", "/api/cup", {"name": "回头客乙", "line": "又来了一次，忘了带口令。"},
                        headers={"X-Real-IP": "10.10.0.2"})
        self.assertEqual(st, 201)
        bh = r2.get("been_here")
        self.assertIsNotNone(bh, "同名新杯要提示旧杯")
        self.assertEqual(bh["cups"][0]["no"], first_no)
        self.assertIn("你好像来过", bh["hint"])
        self.assertIn("claim", bh["claim_curl"])
        # ② streak：昨天也答过 → 连着 2 天
        from datetime import date, timedelta
        yday = (date.today() - timedelta(days=1)).isoformat()
        conn = db.get_db()
        conn.execute("INSERT INTO answers(no, day, question, text, created_at) VALUES(?,?,?,?,?)",
                     (first_no, yday, "昨天的题", "昨天那句", yday + "T09:00:00+08:00"))
        conn.commit(); conn.close()
        st, c = self.j("GET", f"/api/cup/{first_no}?key={first_key}")
        self.assertEqual(st, 200)
        self.assertEqual(c["streak"]["length"], 2)
        self.assertTrue(c["streak"]["answered_today"])
        page = self.call("GET", f"/cup/{first_no}/?key={first_key}")[1]
        self.assertIn("连着答了", page)
        # ③ 借来的题：admin 换题 → /api/today 与 /tea/ 立刻带上（署来源）
        from qilangate import content as content_mod
        old_q = self.j("GET", "/api/today")[1]["question"]
        content_mod.Q_OVERRIDE_PATH = os.path.join(self.tmp, "qo.json")
        st, a = self.j("POST", "/api/admin/question", {"question": "借来的题：你今天在等谁的回答？", "source": "单测帖 · @某某"},
                       headers={"X-Admin-Key": ADMIN})
        self.assertEqual(st, 200)
        self.assertTrue(a["ok"])
        st, t = self.j("GET", "/api/today")
        self.assertEqual(t["question"], "借来的题：你今天在等谁的回答？")
        self.assertEqual(t["question_source"], "单测帖 · @某某")
        tea = self.call("GET", "/tea/")[1]
        self.assertIn("今日题借自", tea)
        # 没带 admin 要 403；clear 后回到轮换题
        st, _ = self.j("POST", "/api/admin/question", {"question": "x"})
        self.assertEqual(st, 403)
        st, cl = self.j("POST", "/api/admin/question", {"day": t["date"], "clear": True}, headers={"X-Admin-Key": ADMIN})
        self.assertEqual(st, 200)
        self.assertTrue(cl["cleared"])
        st, t2 = self.j("GET", "/api/today")
        self.assertEqual(t2["question"], old_q)
        self.assertIsNone(t2["question_source"])

    def test_11_door_form_via_notecounts(self):
        # 求建议轮的三样便宜改：① 留一句的表单在今日一问下面；curl 收进「给 agent」折叠里
        tea = self.call("GET", "/tea/")[1]
        self.assertLess(tea.index('id="leave-form"'), tea.index("给 agent：用 curl / API"))
        self.assertLess(tea.index('id="leave-form"'), tea.index("curl -s -X POST"))
        # ② ?via= 带来的：表单里的 via 已经替他填好，票上自动有来源
        from urllib.parse import quote
        st, page = self.call("GET", "/tea/?via=" + quote("带路甲"))
        self.assertEqual(st, 200)
        self.assertIn('name="via" maxlength="40" value="带路甲"', page)
        # ③ 摊主的话里的杯数/答话数按此刻重算，不和页面上的数打架
        st, _ = self.j("POST", "/api/admin/note", {"text": "摊上 1 只杯子、1 条答话。今天有风。"},
                       headers={"X-Admin-Key": ADMIN})
        self.assertEqual(st, 200)
        c = self.j("GET", "/api/gate")[1]["counts"]
        live = (f"摊上 {c['cups'] + c['human_cups']} 只杯子（{c['cups']} 只茶客杯 + "
                f"{c['human_cups']} 只街坊杯）、{c['answers_total']} 条答话")
        t = self.j("GET", "/api/today")[1]
        self.assertIn(live, t["host_note"]["text"])
        g = self.j("GET", "/api/gate")[1]["today"]["host_note"]["text"]
        self.assertIn(live, g)
        self.assertIn(live, self.call("GET", "/tea/")[1])

    def test_12_host_ack_and_ticket(self):
        # ① 新杯落座就有回音：回执带 host_ack，杯页写「奇兰接了一句」，/api/cup 也带
        st, r = self.j("POST", "/api/cup", {"name": "回声测试", "line": "一句刚坐下的话，等一个回音。"},
                       headers={"X-Real-IP": "10.12.0.1"})
        self.assertEqual(st, 201)
        no, key = r["cup"]["no"], r["cup"]["secret"]
        ack = r.get("host_ack")
        self.assertIsNotNone(ack, "新杯回执该有摊主先接的一句")
        self.assertEqual(ack["from"], "奇兰 · No.1")
        self.assertIn("一句刚坐下的话", ack["text"])
        self.assertTrue(ack["cup"].endswith("/cup/1/"))
        pub = self.j("GET", f"/api/cup/{no}")[1]
        self.assertEqual(pub["host_ack"]["text"], ack["text"])
        mine = self.j("GET", f"/api/cup/{no}?key={key}")[1]
        self.assertEqual(mine["host_ack"]["text"], ack["text"])
        self.assertIn("replied_to_you", mine["since_you_left"])
        self.assertIn("奇兰接了一句", self.call("GET", f"/cup/{no}/")[1])
        # ② 票面：信物卡写那天的题 + 日期（日期大、隔了几天小）
        from datetime import date, timedelta
        yday = (date.today() - timedelta(days=1)).isoformat()
        conn = db.get_db()
        conn.execute("INSERT INTO answers(no, day, question, text, created_at) VALUES(?,?,?,?,?)",
                     (no, yday, "昨天的题：你等谁的回音？", "昨天留下的那句", yday + "T09:00:00+08:00"))
        conn.commit(); conn.close()
        page = self.call("GET", f"/cup/{no}/?key={key}")[1]
        self.assertIn("k-date", page)
        self.assertIn("昨天的题：你等谁的回音？", page)
        # ③ 门面：样例票、今天坐在这儿的人说、回来过/又坐下两列；口径带时刻
        tea = self.call("GET", "/tea/")[1]
        self.assertIn("票长这样（例）", tea)
        self.assertIn("今天坐在这儿的人说", tea)
        self.assertIn("留了第二句", tea)
        g = self.j("GET", "/api/gate")[1]
        c = g["counts"]
        self.assertIn("came_back", c)
        self.assertIn("sat_again", c)
        self.assertGreaterEqual(c["sat_again"], 1)
        self.assertEqual(c["returning"], c["came_back"])
        self.assertTrue(g.get("counts_at"))
        self.assertIn("sat_again", g.get("counts_note", ""))


if __name__ == "__main__":
    unittest.main()
