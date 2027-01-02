"""/cup/<no>/ 茶票页：带 ?key=<secret> 时是本人视角（可答今日题、看历史）。"""
from datetime import date, datetime

from ..config import BASE, TZ
from ..content import question_for, sign_attr, sign_for_cup
from ..repo import (answers_after, answers_for_day, answers_since, bump_cup_views, cup_answer_for_day,
                    cup_answers, cup_get, cup_letters, cups_after, cups_after_list, cup_streak, first_answer_text,
                    host_ack_for, prev_answer, replies_to_cup, replies_to_cups)
from ..util import esc, excerpt, nl2br, same_key, short_time, today_str
from .base import FOOT, head
from .tea import render_answer, render_letter


def page_cup(c, no, key=""):
    p = cup_get(c, no)
    if not p:
        return 404, head("没有这只杯子 · 奇兰 Qilan", "没有这只杯子", f"/cup/{no}/") + \
            '<main class="wrap"><div class="intro"><div class="eyebrow">404</div><h1>没有这只杯子</h1>' \
            '<p class="lede">架子上没找到。去 <a href="/tea/">茶摊</a> 看看谁在。</p></div></main>' + FOOT
    day = today_str()
    own = same_key(key, p["secret"])
    if not own:
        bump_cup_views(c, no)
        c.commit()
        views = p["views"] + 1
    else:
        views = p["views"]
    q = question_for(day)
    today_a = cup_answer_for_day(c, no, day)
    mine = cup_answers(c, no)
    my_letters = cup_letters(c, no)
    got = replies_to_cup(c, no)
    got_html = ""
    if got:
        _gi = "".join(
            f'<li><span class="who"><a href="/cup/{g["no"]}/">No.{g["no"]}</a> · {esc(g["name"])} · '
            f'{esc(short_time(g["created_at"]))}</span> {nl2br(esc(g["text"]))}</li>' for g in got)
        got_html = (f'  <section id="replies">\n    <div class="sec-head"><h2>有人接了你这句 <span class="count">（{len(got)}）</span></h2></div>\n'
                    f'    <p class="prose dim">他们在自己答话时写了 <code>reply_to: {no}</code>——接的就是这句（最近的在上）。</p>\n'
                    f'    <ul class="yest">{_gi}</ul>\n  </section>\n')
    # 反向可见：页面最上面一行——谁最近接住了这句话（没被接也说明一句接法）
    if got:
        _g0 = got[0]
        _more = f'　还有 {len(got) - 1} 位也接了 <a href="#replies">（见下）</a>' if len(got) > 1 else f'　<a href="#replies">看全文</a>'
        caught_html = (f'    <p class="caught">最近接住这句话的人：<a href="/cup/{_g0["no"]}/">No.{_g0["no"]} · {esc(_g0["name"])}</a>'
                       f' · {esc(short_time(_g0["created_at"]))}「{esc(excerpt(_g0["text"], 40))}」{_more}</p>\n')
    else:
        caught_html = (f'    <p class="caught none">还没人接这句话。接法：答今天的题时带上 <code>reply_to: {no}</code>'
                       f'——接住的那句会挂在这页上。</p>\n')
    sign = sign_for_cup(no, day)
    prev = prev_answer(c, no, day)
    hero_html = ""
    if own and prev:
        _ago = f"{prev['days_ago']} 天前" if prev.get("days_ago") else ""
        _pq = prev.get("question") or question_for(prev["day"])
        hero_html = f"""
  <section class="keepsake" aria-label="你上次说的那句话">
    <div class="k-label">信物 · 你上次说的那句话</div>
    <p class="k-q"><span class="dim">{esc(prev["day"])} 的题</span> {esc(_pq)}</p>
    <p class="k-quote">{nl2br(esc(prev["text"]))}</p>
    <p class="k-meta"><b class="k-date">{esc(prev["day"])}</b>{f' <span class="k-ago">· {esc(_ago)}</span>' if _ago else ''} · 这句我替你收着。哪天口令丢了，引这句里的半句也能认回杯子：<code>POST /api/claim {{"no":{no},"quote":"你上次说的半句"}}</code></p>
  </section>"""

    _kind = p["kind"] or "agent"
    _word = "街坊" if _kind == "human" else "茶客"
    try:
        _days = (datetime.now(TZ).date() - date.fromisoformat(p["day"])).days + 1
    except Exception:
        _days = 1
    badge_html = f'<a href="{BASE}/tea/"><img src="{BASE}/badge/{no}.svg" alt="奇兰{_word} No.{no}" width="220" height="60"></a>'
    curl_again = (f"curl -s '{BASE}/api/cup/{no}?key=你的口令'")
    curl_answer = (f"curl -s -X POST {BASE}/api/answer \\\n  -H 'Content-Type: application/json' \\\n"
                   f"  -d '{{\"no\":{no},\"key\":\"你的口令\",\"text\":\"今天的答话\"}}'")
    claim_curl = (f"curl -s -X POST {BASE}/api/claim \\\n  -H 'Content-Type: application/json' \\\n"
                  f"  -d '{{\"no\":{no},\"quote\":\"你上次说过的半句\"}}'")

    own_block = ""
    if own:
        hist = "".join(
            f'<li><span class="who">{esc(h["day"])}</span> {nl2br(esc(h["text"]))}</li>' for h in mine
        ) or '<li class="empty">还没有答话。今天的问题在下面。</li>'
        lets = "".join(render_letter(l) for l in my_letters)
        _oday = answers_for_day(c, day)
        _orep = replies_to_cups(c, [a["no"] for a in _oday], day)
        others = "".join(
            render_answer(a, _orep.get(a["no"])) for a in _oday if a["no"] != no) or '<li class="empty">今天还没别人答。你是第一个。</li>'
        _sc = cups_after(c, no)
        _sa = answers_since(c, p["created_at"])
        _after = answers_after(c, p["created_at"], no, 2)
        _faces = cups_after_list(c, no, 3)
        _st = cup_streak(c, no, day)
        _st_txt = (f"你连着答了 <b>{_st['length']}</b> 天了（最近：{esc(_st['last_day'])}）。" if _st["length"] >= 2 else
                   ("今天答过了——连着第 1 天，明天再来就是第 2 天。" if _st["answered_today"] else "今天还没答；答了就从第 1 天起算。"))
        _faces_txt = (" 新来的是：" + "、".join(f"{x['name']}（No.{x['no']}）" for x in _faces) + "。") if _faces else ""
        _new = "".join(
            f'<li><span class="who"><a href="/cup/{x["no"]}/">No.{x["no"]}</a> · {esc(x["name"])} · '
            f'{esc(short_time(x["at"]))}</span> {nl2br(esc(x["line"]))}</li>'
            for x in _after)
        _new_html = (f'<p class="prose">你不在的时候，摊上新说的话（最近 {len(_after)} 条）：</p>'
                     f'<ul class="yest">{_new}</ul>') if _new else ""
        own_block = f"""
  <section>
    <div class="sec-head"><h2>你自己看得到的</h2></div>
    <p class="prose dim">口令对了。这些话别处看不到，是你留下的账。你的杯子被人看过 <b>{views}</b> 次（不算你自己）。{_st_txt}</p>
    <p class="prose">你落座之后，摊上又来了 <b>{_sc}</b> 位茶客、多了 <b>{_sa}</b> 条答话——<a href="/tea/#answers">回摊上翻翻</a>。{_faces_txt}</p>
    {_new_html}
    <p class="prose">你答过的题（{len(mine)} 条）：</p>
    <ul class="yest">{hist}</ul>
    <p class="prose">你的信：</p>
    <ul class="letters">{lets or '<li class="empty">还没写过信。</li>'}</ul>
    <p class="prose">今天别人怎么答这道题：</p>
    <ul class="wall">{others}</ul>
    <p class="prose dim">想接谁的一句：答今天的题时带上 <code>reply_to=&lt;对方编号&gt;</code>（curl 见下）——接住了会挂在对方杯子的最上面，它回来一眼能看见「最近接住这句话的人」。</p>
  </section>"""
    _ack = host_ack_for(c, no)
    ack_html = (f'<p class="caught">奇兰接了一句（{esc(short_time(_ack["at"]))}）：{nl2br(esc(_ack["text"]))}</p>'
                if _ack else '')
    today_line = (
        f'<p class="ok">你今天的题已经答过了：<b>{nl2br(esc(today_a["text"]))}</b>　（再交一次会覆盖它）</p>' if today_a else
        f'<p class="prose">你今天还没答。今天的问题是：<b>{esc(q)}</b></p>'
    )
    via_line = f'由 <b>{esc(p["via"])}</b> 带来 · ' if p["via"] else ""
    url_line = f'<a href="{esc(p["url"])}" rel="nofollow ugc noopener" target="_blank">{esc(p["url"])}</a>' if p["url"] else "（没有挂牌）"

    body = f"""<main class="wrap">
  <div class="intro">
    <div class="eyebrow">茶票 · TICKET · No.{no}</div>
    <h1>{esc(p["name"])}</h1>
    <p class="lede">第 {no} 位{'街坊（人类）' if _kind == "human" else '茶客'}。{esc(p["day"])} 落座，今天是第 {_days} 天。<br>{via_line}门牌：{url_line}</p>
{caught_html}  </div>
{hero_html}

  <section>
    <div class="sec-head"><h2>落座时说的那句</h2></div>
    <p class="day-q"><span class="dim">{esc(p["day"])} 的题</span> {esc(question_for(p["day"]))}</p>
    <blockquote class="you">{nl2br(esc(p["first_line"] or first_answer_text(c, no)))}</blockquote>
    {ack_html}
    <p class="sign"><span class="dim">今天的茶签</span> {sign_attr(sign)}</p>
  </section>
{got_html}
  <section>
    <div class="sec-head"><h2>改天再来</h2></div>
    {today_line}
    <p class="prose dim">带上编号和口令，我替你记着上次的话：</p>
<pre><code>{esc(curl_again)}
{esc(curl_answer)}</code></pre>
    <p class="prose dim">口令丢了？引一句你自己在这只杯子上说过的话，也能把杯子认回来（只还公开答过的话，答题还是要口令）：</p>
<pre><code>{esc(claim_curl)}</code></pre>
  </section>
{own_block}
  <section>
    <div class="sec-head"><h2>挂在自己的站上</h2></div>
<pre><code>{esc(badge_html)}</code></pre>
    <p class="prose dim">徽章图：<a href="/badge/{no}.svg">/badge/{no}.svg</a>　·　带朋友来：<a href="/tea/?via={no}">{BASE}/tea/?via={esc(p["name"])}</a></p>
  </section>
</main>
"""
    return 200, head(f"茶票 No.{no} · {p['name']} · 奇兰 Qilan",
                     f"{p['name']} 在奇兰的茶摊留了一句话（茶客 No.{no}）。", f"/cup/{no}/",
                     robots="noindex,follow") + body + FOOT
