"""页面骨架：<head>（含 canonical / RSS / 内联样式表链接）与页脚。"""
from ..config import BASE
from ..util import esc


def head(title, desc, path, json_alt=None):
    alt = f'<link rel="alternate" type="application/json" href="{json_alt}">\n' if json_alt else ""
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{BASE}{path}">
<meta property="og:image" content="{BASE}/og/og.jpg">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="canonical" href="{BASE}{path}">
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
