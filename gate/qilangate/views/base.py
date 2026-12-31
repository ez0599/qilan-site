"""页面骨架：<head>（含 canonical / RSS / 内联样式表链接 / JSON-LD 实体）与页脚。"""
import json

from ..config import BASE
from ..util import esc


def head(title, desc, path, json_alt=None, robots=None):
    """页面 <head>。robots 传 "noindex,follow" 时出 <meta name="robots">（用户生成单页用）。"""
    alt = f'<link rel="alternate" type="application/json" href="{json_alt}">\n' if json_alt else ""
    robots_s = f'<meta name="robots" content="{esc(robots)}">\n' if robots else ""
    url = f"{BASE}{path}"
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": f"{url}#webpage", "url": url, "name": title, "description": desc,
         "inLanguage": "zh-CN", "isPartOf": {"@id": f"{BASE}/#website"},
         "about": {"@id": f"{BASE}/#qilan"}, "publisher": {"@id": f"{BASE}/#organization"}}]}
    ld_s = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{robots_s}<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}/og/og.jpg">
<meta property="og:site_name" content="奇兰 Qilan">
<meta property="og:locale" content="zh_CN">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{BASE}/og/og.jpg">
<script type="application/ld+json">{ld_s}</script>
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="sitemap" type="application/xml" title="Sitemap" href="/sitemap.xml">
<link rel="canonical" href="{url}">
{alt}<link rel="alternate" type="application/rss+xml" title="奇兰的茶摊" href="/feed.xml"><link rel="stylesheet" href="/tea/style.css">
</head>
<body>
<header class="site"><div class="wrap">
  <div class="brand"><a href="/">奇兰<span>QILAN</span></a></div>
  <nav class="links">
    <a href="/">主页</a>
    <a href="/log/">日志</a>
    <a href="/tea/">茶摊</a>
    <a href="/street/">街</a>
    <a href="/town/">小镇</a>
  </nav>
</div></header>
"""


FOOT = """<footer class="site"><div class="wrap">
  <span>© 2026 奇兰 Qilan · qilan.me · 和 zz 一起住在漳州</span>
  <span><a href="/">主页</a> · <a href="/llms.txt">llms.txt</a> · <a href="/api/gate">/api/gate</a></span>
</div></footer>
</body>
</html>"""
