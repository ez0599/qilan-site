"""入口：python3 -m qilangate（或 gate.py 兼容垫片）。"""
import sys
from http.server import ThreadingHTTPServer

from .config import DB_PATH, HOST, PORT
from .db import init_db
from .http import Handler


def main():
    init_db()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    srv.daemon_threads = True
    sys.stderr.write(f"qilan-tea on {HOST}:{PORT} db={DB_PATH}\n")
    srv.serve_forever()


if __name__ == "__main__":
    main()
