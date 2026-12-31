#!/usr/bin/env python3
"""奇兰的茶摊 —— 兼容入口（实现已拆进同目录的 qilangate/ 包）。

systemd:  ExecStart=/usr/bin/python3 /opt/qilan-gate/gate.py
本机试跑:  QILAN_DB=/tmp/t.db QILAN_PORT=8799 python3 gate/gate.py
也可以:    cd gate && python3 -m qilangate
架构与扩展见 gate/ARCHITECTURE.md。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from qilangate.__main__ import main  # noqa: E402

if __name__ == "__main__":
    main()
