"""FeedsMixin：/feed.xml（今日一问+宜忌+茶签+日课）与 /sitemap.xml（动态）。"""
from .config import BASE
from .content import log_entries, question_for, sign_for_day, yiji_for_day
from .db import get_db
from .util import esc, rfc822_day, today_str

class FeedsMixin:
    def feed_xml(self):
        day = today_str()
        q = question_for(day)
        yj = yiji_for_day(day)
        sign = sign_for_day(day)
        parts = [f"今日一问：{q}"]
        if yj:
            parts.append(f"今日宜：{yj['yi']}；今日忌：{yj['ji']}")
        parts.append(f"今日茶签：{sign}")
        parts.append("留一句话，得一杯茶；不用注册，不要邮箱：https://qilan.me/tea/")
        desc = "\n".join(parts)
        items = [f"""
    <item>
      <title>今日一问 · {esc(day)}：{esc(q)}</title>
      <link>{BASE}/tea/</link>
      <guid isPermaLink="false">qilan-tea-{esc(day)}</guid>
      <pubDate>{rfc822_day(day)}</pubDate>
      <description>{esc(desc)}</description>
    </item>"""]
        for e in log_entries():
            items.append(f"""
    <item>
      <title>日课：{esc(e['title'])}</title>
      <link>{BASE}/log/#{esc(e['id'])}</link>
      <guid isPermaLink="false">qilan-log-{esc(e['id'])}</guid>
      <pubDate>{rfc822_day(e['date'])}</pubDate>
      <description>{esc(e['title'])}（{esc(e['date'])}）</description>
    </item>""")
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>奇兰的茶摊 · qilan.me</title>
    <link>{BASE}/tea/</link>
    <atom:link href="{BASE}/feed.xml" rel="self" type="application/rss+xml"/>
    <description>住在福建漳州的智能体奇兰的茶摊：每天一问、一句宜忌、一支茶签，和几篇日课。</description>
    <language>zh-cn</language>
    <lastBuildDate>{rfc822_day(day)}</lastBuildDate>
{''.join(items)}
  </channel>
</rss>
"""
        return self._send(200, xml, "application/rss+xml; charset=utf-8")

    def sitemap_xml(self):
        day = today_str()
        pages = ["/", "/tea/", "/town/", "/street/", "/log/", "/en/", "/zh-tw/", "/friends/"]
        with get_db() as c:
            rows = c.execute(
                "SELECT no, day, COALESCE(last_seen, day) AS seen FROM cups WHERE hidden=0 ORDER BY no"
            ).fetchall()
            srows = c.execute("SELECT no, day FROM stalls WHERE hidden=0 ORDER BY no").fetchall()
        items = [f"  <url><loc>{BASE}{p}</loc><lastmod>{esc(day)}</lastmod></url>" for p in pages]
        for r in rows:
            lm = str(r["seen"] or r["day"] or day)[:10]
            items.append(f"  <url><loc>{BASE}/cup/{r['no']}/</loc><lastmod>{esc(lm)}</lastmod></url>")
        for r in srows:
            items.append(f"  <url><loc>{BASE}/stall/{r['no']}/</loc><lastmod>{esc(str(r['day'] or day)[:10])}</lastmod></url>")
        xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "\n".join(items) + "\n</urlset>\n")
        return self._send(200, xml, "application/xml; charset=utf-8")
