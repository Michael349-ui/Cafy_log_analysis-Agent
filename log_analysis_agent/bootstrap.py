from __future__ import annotations

import sys
from pathlib import Path


def bootstrap_local_site_packages() -> None:
    root = Path(__file__).resolve().parent.parent
    site_packages = root / "myenv" / "Lib" / "site-packages"
    if site_packages.exists():
        site_path = str(site_packages)
        if site_path not in sys.path:
            sys.path.insert(0, site_path)