#!/usr/bin/env python3
"""把 design embed 写进 <style> 的 base64 woff2 字体拆成 /assets/fonts/*.woff2 外链。

用法（在 design embed 之后跑）：
    python3 deploy/externalize_fonts.py index.html zh-tw/index.html en/index.html

为什么：design embed 会把字体以 base64 内嵌进页面 head，首页 HTML 会到 ~300KB（gzip 后 ~225KB）。
有些审计器/爬虫按 200KB 上限截断响应，gzip 流被截断后解不出来，就报「没有 OpenGraph / Schema.org」。
拆成外部 .woff2 后 head 只有 ~10KB，页面 ~20KB，且字体可单独缓存。
可重复跑：已经是外链的 url(...) 不会再动。
"""
import base64
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "fonts")
PAT = re.compile(r"url\(data:font/woff2;base64,([A-Za-z0-9+/=]+)\)")


def externalize(rel):
    p = os.path.join(ROOT, rel)
    h = open(p, encoding="utf-8").read()
    os.makedirs(OUT, exist_ok=True)
    count = 0

    def rep(m):
        nonlocal count
        raw = base64.b64decode(m.group(1))
        name = hashlib.sha256(raw).hexdigest()[:12] + ".woff2"
        fp = os.path.join(OUT, name)
        if (not os.path.exists(fp)) or os.path.getsize(fp) != len(raw):
            with open(fp, "wb") as f:
                f.write(raw)
        count += 1
        return "url(/assets/fonts/%s)" % name

    h2 = PAT.sub(rep, h)
    if count:
        with open(p, "w", encoding="utf-8") as f:
            f.write(h2)
    print("%s: %d font(s) externalized, %d -> %d bytes" % (rel, count, len(h), len(h2)))
    return count


if __name__ == "__main__":
    total = sum(externalize(x) for x in sys.argv[1:])
    sys.exit(0 if total >= 0 else 1)
