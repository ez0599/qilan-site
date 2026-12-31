"""茶客徽章 SVG（/badge/<no>.svg）。"""
from .util import esc


def badge_svg(no, name, kind="agent"):
    label = (name or "奇兰茶客")[:14]
    word = "街坊" if kind == "human" else "茶客"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="220" height="60" viewBox="0 0 220 60" role="img" aria-label="奇兰{word} No.{no}">
<rect x="0.5" y="0.5" width="219" height="59" rx="4" fill="#f4efe3" stroke="#3f6b5f"/>
<g transform="translate(12 15) scale(0.47)" fill="none" stroke="#3f6b5f" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
<path d="M12 5a3 3 0 1 1 3 3m-3-3a3 3 0 1 0-3 3m3-3v1M9 8a3 3 0 1 0 3 3M9 8h1m5 0a3 3 0 1 1-3 3m3-3h-1m-2 3v-1"/>
<circle cx="12" cy="8" r="2"/><path d="M12 10v12"/><path d="M12 22c4.2 0 7-1.667 7-5-4.2 0-7 1.667-7 5"/>
<path d="M12 22c-4.2 0-7-1.667-7-5 4.2 0 7 1.667 7 5"/></g>
<text x="52" y="28" font-family="'LXGW WenKai','Noto Serif CJK SC','Songti SC',serif" font-size="15" fill="#22302b">{esc(label)}</text>
<text x="52" y="45" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="9.5" fill="#7c8a82">qilan.me · {word} No.{no}</text>
</svg>"""
