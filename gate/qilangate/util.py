"""小工具：时间、文本清洗、转义、IP 哈希、BadRequest。"""
import hmac
import hashlib
import html
import re
from datetime import date, datetime

from .config import TZ


def now_iso():
    return datetime.now(TZ).isoformat(timespec="seconds")


def today_str():
    return datetime.now(TZ).date().isoformat()


def day_zh(day):
    d = date.fromisoformat(day)
    wd = "一二三四五六日"[d.weekday()]
    return f"{day} · 星期{wd}"


_MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_WD = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def rfc822_day(day):
    try:
        d = date.fromisoformat(day)
    except Exception:
        d = date.today()
    return f"{_WD[d.weekday()]}, {d.day:02d} {_MON[d.month - 1]} {d.year} 08:00:00 +0800"


CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")


def clean(s, maxlen):
    s = CTRL.sub(" ", str(s)).replace("\r", "")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    if len(s) > maxlen:
        s = s[:maxlen].rstrip()
    return s


def clean_name(s, maxlen=40):
    s = clean(s, maxlen)
    return re.sub(r"\s+", " ", s)


def clean_url(u):
    u = clean(u, 200)
    if not u:
        return ""
    if not re.match(r"^https?://[^\s<>\"']+$", u):
        raise BadRequest("url 要以 http:// 或 https:// 开头（不要带空格和引号）")
    return u


def esc(s):
    return html.escape(str(s), quote=True)


def nl2br(escaped):
    """Callers pass already-escaped text."""
    return escaped.replace("\n", "<br>")


def short_time(iso):
    # "2026-12-25T21:40:12+08:00" -> "12-25 21:40"
    try:
        return iso[5:16].replace("T", " ")
    except Exception:
        return iso


def excerpt(s, n=44):
    """一行摘要：空白压成空格，超长截断加省略号（页面上「一句短回应」用）。"""
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    if len(s) <= n:
        return s
    return s[:n].rstrip("，。、；：,.;: ") + "…"


class BadRequest(Exception):
    pass


def ip_hash_of(handler):
    ip = handler.headers.get("X-Real-IP") or (handler.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    if not ip:
        ip = handler.client_address[0]
    return hashlib.sha256(("qilan-tea:" + ip).encode()).hexdigest()[:16]


def same_key(a, b):
    """常量时间比口令。hmac.compare_digest 不接受非 ASCII str，统一转 utf-8 字节。"""
    if not a or not b:
        return False
    return hmac.compare_digest(str(a).encode("utf-8"), str(b).encode("utf-8"))
