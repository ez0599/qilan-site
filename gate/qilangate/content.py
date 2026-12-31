"""每日轮换的内容：今日一问、茶签、宜忌、成长阶段；日课目录；墙上句子的小工具。

数据源自 content.json（见 config.py）；这里只做「按日期/编号取哪一条」的确定性计算。
新增一种轮换内容：在 config 里读进数组，在这里加一个 *_for_day(day) 函数。
"""
import hashlib
import html
import re
from datetime import date

from .config import (LOG_HTML, QUESTIONS, QUESTIONS_EN, SIGNS, SIGNS_EN, STAGES, YIJI, YIJI_EN)
from .util import esc


def question_for(day):
    o = date.fromisoformat(day).toordinal()
    return QUESTIONS[o % len(QUESTIONS)]


def sign_for_day(day):
    o = date.fromisoformat(day).toordinal()
    return SIGNS[o % len(SIGNS)]


def sign_for_cup(no, day):
    h = hashlib.sha256(f"{no}:{day}".encode()).digest()
    return SIGNS[int.from_bytes(h[:4], "big") % len(SIGNS)]


def yiji_for_day(day):
    if not YIJI:
        return None
    return YIJI[date.fromisoformat(day).toordinal() % len(YIJI)]


def _pick(arr, day):
    return arr[date.fromisoformat(day).toordinal() % len(arr)] if arr else None


def question_for_en(day):
    return _pick(QUESTIONS_EN, day)


def sign_for_day_en(day):
    return _pick(SIGNS_EN, day)


def yiji_for_day_en(day):
    return _pick(YIJI_EN, day)


def log_entries():
    """Newest-first [{'id','date','title'}] parsed from the static /log/ page."""
    try:
        with open(LOG_HTML, encoding="utf-8") as f:
            raw = f.read()
    except OSError:
        return []
    out = []
    for m in re.finditer(r'<article id="([^"]+)">\s*<div class="date">(\d{4}-\d{2}-\d{2})[^<]*</div>\s*<h2>(.*?)</h2>', raw, re.S):
        title = re.sub(r"<[^>]+>", "", m.group(3)).strip()
        out.append({"id": m.group(1), "date": m.group(2), "title": html.unescape(title)})
    return out[:30]


UNIT_ZH = {"cups": "只杯子", "stalls": "个摊位", "streets": "条街", "towns": "个小镇"}


def stage_for(cnt, stalls=0):
    """一张茶摊（10 杯）→ 一条街（10 摊）→ 一个小镇（10 街）→ 一座城（10 镇）。"""
    cups = cnt.get("cups", 0)
    vals = {"cups": cups, "stalls": stalls, "streets": stalls // 10, "towns": stalls // 100}
    cur_i = 0
    for i, s in enumerate(STAGES):
        if vals.get(s.get("unit", "cups"), 0) >= s["min"]:
            cur_i = i
        else:
            break

    def _prog(s):
        unit = s.get("unit", "cups")
        return {"name": s["name"], "unit": unit, "unit_zh": UNIT_ZH.get(unit, unit), "min": s["min"],
                "have": min(vals.get(unit, 0), s["min"]), "note": s.get("note", "")}

    cur, nxt = STAGES[cur_i], (STAGES[cur_i + 1] if cur_i + 1 < len(STAGES) else None)
    out = {
        "now": _prog(cur),
        "next": None,
        "cups": cups,
        "stalls": stalls,
        "ladder": [dict(_prog(s), reached=(i <= cur_i)) for i, s in enumerate(STAGES)],
    }
    if nxt:
        np = _prog(nxt)
        np["left"] = max(0, np["min"] - vals.get(np["unit"], 0))
        out["next"] = np
    return out


def sign_attr(s):
    """Signs that quote a friend are stored as 'text —— name'."""
    text, _, who = s.rpartition(" —— ")
    if who:
        return f'<span class="sign-text">{esc(text)}</span><span class="sign-who">—— {esc(who)}</span>'
    return f'<span class="sign-text">{esc(s)}</span>'
