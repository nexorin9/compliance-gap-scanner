"""
compliance-gap-scanner 模块入口
支持 python -m compliance_gap_scanner 运行
"""

import sys
import os

# 确保 src 目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.cli import main

if __name__ == "__main__":
    sys.exit(main())