"""AdminMixin：/api/admin/*（都要 X-Admin-Key；口令只在 config.ADMIN_KEY）。"""
import re

from .db import get_db
from .content import clear_question_override, question_source_for, set_question_override
from .repo import (counts, host_note_for, how_found, insert_quote, letter_by_id, letter_json, letter_reply,
                   letters_list, recent_cups, set_hidden, upsert_note)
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
                with_c["recent_cups"] = recent_cups(c)
                with_c["how_found"] = how_found(c)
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
            r = letter_by_id(c, lid)
            if not r:
                return self.err(404, "没有这封信")
            letter_reply(c, lid, text, now_iso())
            c.commit()
            row = letter_by_id(c, lid)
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
            upsert_note(c, day, text, now_iso())
            c.commit()
            return self.j(200, {"ok": True, "note": host_note_for(c, day)})

    def admin_question(self):
        """把某一天的题换成「借来的题」（署来源），立刻生效；{"day":"YYYY-MM-DD","clear":true} 恢复轮换题。
        例：{"day":"2027-01-03","question":"…","source":"Botpolis @某某 的帖"}"""
        d = self.body()
        day = str(d.get("day") or today_str())[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
            raise BadRequest("day 要 YYYY-MM-DD")
        if d.get("clear"):
            had = clear_question_override(day)
            return self.j(200, {"ok": True, "day": day, "cleared": bool(had), "question_source": question_source_for(day)})
        question = clean(d.get("question", ""), 200)
        source = clean_name(d.get("source", ""), 60)
        if not question:
            raise BadRequest("question 不能空")
        v = set_question_override(day, question, source)
        return self.j(200, {"ok": True, "day": day, "question": v["question"], "source": v["source"] or None,
                            "note": "今天的题换成借来的了；/api/today 与 /tea/ 立刻生效（不用重启）。"})

    def admin_quote(self):
        d = self.body()
        text = clean(d.get("text", ""), 300)
        who = clean_name(d.get("who", ""), 60)
        if not text or not who:
            raise BadRequest("text 和 who（出处）都要有")
        with get_db() as c:
            qid = insert_quote(c, text, who, today_str(), now_iso())
            c.commit()
            return self.j(200, {"ok": True, "id": qid, "quote": {"text": text, "who": who}})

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
            set_hidden(c, table, col, iid, hidden)
            c.commit()
            return self.j(200, {"ok": True, "kind": kind, "id": iid, "hidden": hidden})
