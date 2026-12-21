"""A new Fly or Docker volume starts root-owned. Drop privileges before serving."""

import os
import sys
from pathlib import Path

if __name__ == "__main__":
    os.umask(0o077)
    if os.geteuid() == 0:
        root = Path("/data")
        os.chown(root, 10001, 10001)
        for item in root.glob("rescue.db*"):
            if item.is_file() and not item.is_symlink():
                os.chown(item, 10001, 10001)
        os.setgroups([])
        os.setgid(10001)
        os.setuid(10001)
    os.execv(sys.executable, [sys.executable, "server.py"])
