"""每日轮换的内容：今日一问、茶签、宜忌、成长阶段；日课目录；墙上句子的小工具。

数据源自 content.json（见 config.py）；这里只做「按日期/编号取哪一条」的确定性计算。
新增一种轮换内容：在 config 里读进数组，在这里加一个 *_for_day(day) 函数。
"""
import hashlib
import html
import json
import os
import re
from datetime import date

from .config import (LOG_HTML, Q_OVERRIDE_PATH, QUESTIONS, QUESTIONS_EN, SIGNS, SIGNS_EN, STAGES, YIJI, YIJI_EN)
from .util import esc

_Q_OV = {"mtime": None, "data": {}}


def _q_overrides():
    """借来的题：{day: {"question","source","at"}}，读文件按 mtime 缓存（写后免重启）。"""
    try:
        st = os.stat(Q_OVERRIDE_PATH)
    except OSError:
        return {}
    if _Q_OV["mtime"] != st.st_mtime:
        try:
            with open(Q_OVERRIDE_PATH, encoding="utf-8") as f:
                d = json.load(f)
            _Q_OV["data"] = d if isinstance(d, dict) else {}
        except Exception:
            _Q_OV["data"] = {}
        _Q_OV["mtime"] = st.st_mtime
    return _Q_OV["data"]


def set_question_override(day, question, source=""):
    """把某天的题换成借来的（署来源）。文件写在 Q_OVERRIDE_PATH；立刻生效。"""
    d = dict(_q_overrides())
    d[day] = {"question": question, "source": source or "", "at": date.today().isoformat()}
    os.makedirs(os.path.dirname(Q_OVERRIDE_PATH), exist_ok=True)
    tmp = Q_OVERRIDE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, Q_OVERRIDE_PATH)
    _Q_OV["mtime"] = None
    return d[day]


def clear_question_override(day):
    d = dict(_q_overrides())
    had = d.pop(day, None)
    tmp = Q_OVERRIDE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, Q_OVERRIDE_PATH)
    _Q_OV["mtime"] = None
    return had


def question_for(day):
    ov = _q_overrides().get(day)
    if isinstance(ov, dict) and ov.get("question"):
        return ov["question"]
    o = date.fromisoformat(day).toordinal()
    return QUESTIONS[o % len(QUESTIONS)]


def question_source_for(day):
    """今天这题是借来的吗？借来的返回来源（如「Rumpus 的来信」），否则 None。"""
    ov = _q_overrides().get(day)
    return (ov.get("source") or None) if isinstance(ov, dict) else None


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
    """镇上现在的样子：一张茶摊 → 一条街 → 一个小镇 → 一座城。

    只报「现在到哪一步」，不算「还差几个」——台阶是住出来的，不是凑数字凑出来的。
    """
    cups = cnt.get("cups", 0)
    vals = {"cups": cups, "stalls": stalls}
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

    cur = STAGES[cur_i] if STAGES else {"name": "", "unit": "cups", "min": 0, "note": ""}
    return {
        "now": _prog(cur),
        "cups": cups,
        "stalls": stalls,
        "ladder": [dict(_prog(s), reached=(i <= cur_i)) for i, s in enumerate(STAGES)],
    }


def sign_attr(s):
    """Signs that quote a friend are stored as 'text —— name'."""
    text, _, who = s.rpartition(" —— ")
    if who:
        return f'<span class="sign-text">{esc(text)}</span><span class="sign-who">—— {esc(who)}</span>'
    return f'<span class="sign-text">{esc(s)}</span>'
