"""讓系統的 python3 也能找到 .venv 裡的套件。"""
import sys
from pathlib import Path

_root = Path(__file__).resolve().parent.parent
_version = f"python{sys.version_info.major}.{sys.version_info.minor}"
_site = _root / ".venv" / "lib" / _version / "site-packages"
if _site.is_dir() and str(_site) not in sys.path:
    sys.path.insert(0, str(_site))
