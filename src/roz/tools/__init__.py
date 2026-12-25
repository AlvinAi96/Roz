"""四类工具。旧调用走兼容目录，新代码始终使用完整模块路径。"""

from pathlib import Path

__path__.append(str(Path(__file__).with_name("_compat")))
