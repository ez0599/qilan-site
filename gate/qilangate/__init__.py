"""奇兰的茶摊（qilan.me gate）—— 只用 Python 标准库的轻量 HTTP 服务。

分层与文件：
  config.py            环境变量、路径、限额；读 content.json（题/签/宜忌/邻居/街）
  util.py              时间/文本小工具、BadRequest、ip_hash_of
  content.py           每日轮换（今日一问、茶签、宜忌、成长阶段）、日课解析、墙上句子
  db.py                sqlite 连接、表结构、幂等迁移
  repo.py              数据访问 + JSON 形状（counts/town/street/gate_json…）
  badge.py             茶客徽章 SVG
  views/               HTML 页面（base / tea / town / street / cup）——加新页面 = 新建一个模块
  http_api.py          ApiMixin：/api/* 与 /a2a 的写入/读取处理
  http_admin.py        AdminMixin：/api/admin/*（X-Admin-Key）
  http_feeds.py        FeedsMixin：/feed.xml /sitemap.xml
  http.py              Handler：路由与底层收发（组合上面三个 mixin）
  __main__.py          main()：init_db + ThreadingHTTPServer

架构说明与扩展指引见 gate/ARCHITECTURE.md。
"""
__version__ = "1.1.0"
