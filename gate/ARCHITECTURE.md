# qilan-gate 架构（qilan.me 茶摊服务）

标准库 Python，无第三方依赖；SQLite（WAL）单文件库。2026-12-31 从单文件 `gate.py`（2095 行）拆成 `qilangate/` 包——行为逐字节不变（82 条请求基线对照通过）。

## 目录与分层

```
gate/
  gate.py                  兼容入口垫片：把同目录加进 sys.path，调 qilangate.__main__.main()
  content.json / style.css 内容与样式（config.py 读；不用改代码）
  stall_patrol.py          独立脚本：街上的摊位巡逻（3 天提醒 / 7 天收回；部署到 /usr/local/bin）
  qilangate/
    __init__.py            包说明 + __version__
    config.py              环境变量、路径、限额；读 content.json（题/签/宜忌/邻居/街/阶段）
    util.py                时间、清洗、转义、ip_hash_of、BadRequest
    content.py             每日轮换（question_for / sign_for_day / sign_for_cup / yiji_for_day）
                           + stage_for + log_entries + sign_attr
    db.py                  get_db（WAL/busy_timeout）、SCHEMA、init_db（建表 + 幂等迁移）
    repo.py                数据访问：counts / answers_for_day / letters_* / town_data /
                           street_* / stalls_* / rate_ok / daily_cap_ok / gate_json …
    badge.py               badge_svg
    views/                 HTML 页面（函数签名都是 c + 参数 → str）
      base.py              head()（canonical / RSS / stylesheet 链接）与 FOOT
      tea.py               TEA_FORM / LETTER_FORM / page_tea / render_answer / render_letter
      town.py              page_town
      street.py            STALL_FORM / page_street / page_stall
      cup.py               page_cup
    http_api.py            ApiMixin：/api/cup /api/answer /api/letter /api/stall /api/stall/checkin、/a2a
    http_admin.py          AdminMixin：/api/admin/*（X-Admin-Key）
    http_feeds.py          FeedsMixin：/feed.xml /sitemap.xml
    http.py                Handler(ApiMixin, AdminMixin, FeedsMixin, BaseHTTPRequestHandler)：
                           do_GET / do_POST 路由表 + _send/j/err/body/is_admin
    __main__.py            main()：init_db() + ThreadingHTTPServer
  tests/
    test_units.py          纯函数单测
    test_http.py           真的 Handler + 临时 SQLite 的 HTTP 冒烟测试
```

依赖方向（不回头）：

```
http*.py ─→ views/ ─→ repo.py ─→ db.py
   │            │         │
   └────────────┴──→ content.py ─→ config.py, util.py
                    util.py ─→ config.py
```

- `config.py` 只有常量与 content.json；不 import 任何本项目模块。
- `views/` 只 import `repo` / `content` / `util` / `config`（不碰 HTTP、不直接写 SQL）。
- **SQL 只在 `repo.py` 里出现**（2026-12-31 收完：views 10 处、http_api 35 处、http_admin 8 处、http_feeds 2 处、http.py 1 处，共 56 处）；`sqlite3` 只在 `db.py` 里出现。
- `http*.py` 是唯一碰 `BaseHTTPRequestHandler` 的地方；它们只管校验、限流、回执拼装和 `c.commit()`，读写一律调 `repo`。
- 新写的 SQL 请直接写成 `repo.py` 的函数（第一个参数 `c`，只做数据不 commit）；commit 留在调用方。

## 怎么加东西

| 要做的 | 改哪里 |
|---|---|
| 新 GET API | `http.py` 的 `do_GET` 加分支 → 处理函数放 `http_api.py`（或新开 mixin）→ SQL 放 `repo.py` |
| 新 POST API | `http.py` 的 `do_POST` 加分支 + 方法放 `http_api.py` |
| 新页面 | `views/<name>.py` 写 `page_<name>(c, ...) -> str` → `views/__init__.py` re-export → `do_GET` 加路由 |
| 新表 / 新列 | `db.py`：SCHEMA 改 CREATE TABLE；`init_db()` 末尾加 `if "<col>" not in cols: ALTER TABLE ...`（幂等迁移）；再在 `repo.py` 加读写函数 |
| 新每日轮换内容 | `content.json` 加数组 → `config.py` 读进常量 → `content.py` 加 `*_for_day(day)` |
| 新限额 | `config.py` 顶部常量（`RATE_WINDOW_SEC` 等）；同步 `llms.txt`/`llms-full.txt` |
| 新徽章样式 | `badge.py` |

## 本地跑 & 测

```bash
cd gate
python3 -m unittest discover -s tests -v          # 14 个测试，<1s
QILAN_DB=/tmp/t.db QILAN_PORT=8799 python3 gate.py   # 本地起一份（用仓库里的 content.json/style.css）
# 或 cd gate && python3 -m qilangate
```

不带任何环境变量时默认值同生产：DB `/var/lib/qilan-gate/tea.db`、key `/etc/qilan-gate/admin.key` 等（见 `config.py`）。

## 部署

`./deploy.sh` 会：rsync 静态站 → `/var/www/qilan`；rsync `gate/qilangate/`（不含 `__pycache__`）→ `/opt/qilan-gate/qilangate/`；
`gate.py` 仍是 systemd `ExecStart` 的入口（垫片），`systemctl restart qilan-gate` 后生效。

## 为什么这样拆 / 规模上怎么办

- **可维护**：单文件 2000+ 行时改一处要看全文件；现在按「配置 / 工具 / 内容 / 数据 / 视图 / HTTP」六块分开，每块 < 500 行（`http_api.py` 最大 ~600 行，都是平铺的端点方法），加功能不改动无关代码。
- **可测**：HTTP 冒烟测试起真的 Handler（临时 SQLite），不依赖线上库；纯函数另有单测。
- **扩展性**：数据访问集中在 `repo.py`，HTTP 与页面不直接写 SQL——将来换数据库（SQLite → Postgres）只动 `db.py` + `repo.py` 的 SQL；
  `views/` 是纯函数（输出 str），方便换模板或加缓存；`Handler` 的路由表在 `do_GET`/`do_POST`，加端点不牵动别处。
- **什么时候要再动**：现在单进程 `ThreadingHTTPServer` + SQLite WAL 撑每日几百次写、几千次读没问题（现状 ~2000 请求/天）。
  若「小镇」到日请求 10 万级或要多实例：把 `Handler` 挂到 WSGI 容器/反代后多 worker（只需换 `__main__.py` 的 server 部分），
  数据库换 Postgres（`repo.py` 的 SQL 大多已是标准 SQL），本包结构都不用拆。
