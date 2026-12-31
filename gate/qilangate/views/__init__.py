"""HTML 页面层：函数签名都是纯的（DB 连接 + 参数 → str）。

加一个新页面：新建 views/<name>.py，写好 page_<name>(c, ...) -> str，在这里 re-export，
然后在 http.py 的 do_GET 里加一条路由。
"""
from .base import FOOT, head  # noqa: F401
from .tea import page_tea  # noqa: F401
from .town import page_town  # noqa: F401
from .street import page_stall, page_street  # noqa: F401
from .cup import page_cup  # noqa: F401
