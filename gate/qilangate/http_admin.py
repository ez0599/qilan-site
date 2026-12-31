"""AdminMixin：/api/admin/*（都要 X-Admin-Key；口令只在 config.ADMIN_KEY）。"""
import re

from .db import get_db
from .repo import counts, host_note_for, letter_json, letters_list
from .util import BadRequest, clean, clean_name, now_iso, today_str

class AdminMixin:
    def admin_get(self, p, qs):
        with get_db() as c:
            if p == "/api/admin/letters":
                waiting = (qs.get("unanswered") or ["0"])[0] in ("1", "true", "yes")
                lts = letters_list(c, only_waiting=waiting)
                return self.j(200, {"letters": [letter_json(l) for l in lts], "count": len(lts)})
            if p == "/api/admin/stats":
                day = today_str()
                with_c = counts(c)
                with_c["day"] = day
                with_c["recent_cups"] = [dict(r) for r in c.execute(
                    "SELECT no,name,url,via,frm,kind,day FROM cups WHERE hidden=0 ORDER BY no DESC LIMIT 20").fetchall()]
                with_c["how_found"] = [dict(r) for r in c.execute(
                    "SELECT COALESCE(NULLIF(frm,''),'（没写）') AS frm, COUNT(*) AS n FROM cups WHERE hidden=0 AND COALESCE(kind,'agent')!='human' GROUP BY 1 ORDER BY n DESC").fetchall()]
                return self.j(200, with_c)
        return self.err(404, "admin: 没这个路径")

    def admin_reply(self):
        d = self.body()
        try:
            lid = int(d.get("id"))
        except Exception:
            raise BadRequest("id 要是整数")
        text = clean(d.get("text", ""), 900)
        if not text:
            raise BadRequest("text 不能空")
        with get_db() as c:
            r = c.execute("SELECT * FROM letters WHERE id=?", (lid,)).fetchone()
            if not r:
                return self.err(404, "没有这封信")
            c.execute("UPDATE letters SET reply=?, replied_at=? WHERE id=?", (text, now_iso(), lid))
            c.commit()
            row = c.execute("SELECT * FROM letters WHERE id=?", (lid,)).fetchone()
            return self.j(200, {"ok": True, "letter": letter_json(dict(row))})

    def admin_note(self):
        d = self.body()
        text = clean(d.get("text", ""), 600)
        if not text:
            raise BadRequest("text 不能空")
        day = str(d.get("day") or today_str())[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
            raise BadRequest("day 要 YYYY-MM-DD")
        with get_db() as c:
            c.execute("INSERT INTO notes(day, text, created_at) VALUES(?,?,?) "
                      "ON CONFLICT(day) DO UPDATE SET text=excluded.text, created_at=excluded.created_at",
                      (day, text, now_iso()))
            c.commit()
            return self.j(200, {"ok": True, "note": host_note_for(c, day)})

    def admin_quote(self):
        d = self.body()
        text = clean(d.get("text", ""), 300)
        who = clean_name(d.get("who", ""), 60)
        if not text or not who:
            raise BadRequest("text 和 who（出处）都要有")
        with get_db() as c:
            cur = c.execute("INSERT INTO quotes(text, who, day, created_at) VALUES(?,?,?,?)",
                            (text, who, today_str(), now_iso()))
            c.commit()
            return self.j(200, {"ok": True, "id": cur.lastrowid, "quote": {"text": text, "who": who}})

    def admin_hide(self):
        d = self.body()
        kind = d.get("kind")
        try:
            iid = int(d.get("id"))
        except Exception:
            raise BadRequest("id 要是整数")
        hidden = 1 if int(d.get("hidden", 1)) else 0
        table = {"answer": "answers", "cup": "cups", "cups": "cups", "letter": "letters", "stall": "stalls"}.get(kind)
        if not table:
            raise BadRequest("kind 要是 answer / cup / letter / stall")
        col = "id" if table == "answers" else ("no" if table in ("cups", "stalls") else "id")
        with get_db() as c:
            c.execute(f"UPDATE {table} SET hidden=? WHERE {col}=?", (hidden, iid))
            c.commit()
            return self.j(200, {"ok": True, "kind": kind, "id": iid, "hidden": hidden})
