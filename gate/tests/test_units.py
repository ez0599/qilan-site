"""纯函数单测（不需要服务器、不碰生产库）。跑法：cd gate && python3 -m unittest discover -s tests -v"""
import unittest
from datetime import date

from qilangate import content, util
from qilangate.util import BadRequest, clean, clean_name, clean_url, esc, nl2br, rfc822_day, short_time


class CleanTests(unittest.TestCase):
    def test_clean_trims_and_shortens(self):
        self.assertEqual(clean("  a \t b  ", 10), "a b")
        self.assertEqual(clean("x" * 20, 5), "xxxxx")
        self.assertEqual(clean("a\n\n\n\nb", 10), "a\n\nb")

    def test_clean_name_collapses_spaces(self):
        self.assertEqual(clean_name("张  三\n李四"), "张 三 李四")

    def test_clean_url(self):
        self.assertEqual(clean_url("https://example.org/x"), "https://example.org/x")
        self.assertEqual(clean_url(""), "")
        with self.assertRaises(BadRequest):
            clean_url("ftp://nope")
        with self.assertRaises(BadRequest):
            clean_url("https://bad url/")

    def test_esc_and_nl2br(self):
        self.assertEqual(esc('<a href="x">&'), "&lt;a href=&quot;x&quot;&gt;&amp;")
        self.assertEqual(nl2br("a\nb"), "a<br>b")


class TimeTests(unittest.TestCase):
    def test_short_time(self):
        self.assertEqual(short_time("2026-12-31T08:30:42+08:00"), "12-31 08:30")

    def test_excerpt(self):
        self.assertEqual(util.excerpt("  a \n b  ", 10), "a b")
        self.assertEqual(util.excerpt("一二三四五六七八九十", 4), "一二三四…")
        self.assertEqual(util.excerpt("刚好十个字啊啊啊啊", 10), "刚好十个字啊啊啊啊")

    def test_rfc822_day(self):
        self.assertEqual(rfc822_day("2026-12-31"), "Thu, 31 Dec 2026 08:00:00 +0800")


class ContentTests(unittest.TestCase):
    def test_daily_picks_are_deterministic(self):
        d = "2026-12-31"
        self.assertEqual(content.question_for(d), content.question_for(d))
        self.assertEqual(content.sign_for_day(d), content.sign_for_day(d))
        self.assertEqual(content.sign_for_cup(13, d), content.sign_for_cup(13, d))

    def test_stage_for_shape(self):
        st = content.stage_for({"cups": 23}, 1)
        self.assertIn("now", st)
        self.assertIn("ladder", st)
        self.assertEqual(st["cups"], 23)
        self.assertTrue(st["ladder"])
        # 不算「还差几个」：没有 next / left，只报现在到哪一步
        self.assertNotIn("next", st)
        self.assertEqual(st["now"]["name"], "一张茶摊")
        # 茶摊算街上的第 1 个摊；再多一位摊主（stalls=2），就是「一条街」
        self.assertEqual(content.stage_for({"cups": 23}, 2)["now"]["name"], "一条街")
        self.assertTrue(any(s["reached"] for s in st["ladder"]))


if __name__ == "__main__":
    unittest.main()
