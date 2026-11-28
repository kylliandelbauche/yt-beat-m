"""Resolve the installed Windows tools without changing the user's system PATH."""

import os
import sys
from pathlib import Path


def tools_directory() -> Path | None:
    if getattr(sys, "frozen", False) and sys.platform == "win32":
        return Path(sys.executable).resolve().parent / "tools"
    return None


def configure_tools() -> None:
    directory = tools_directory()
    if directory is not None:
        value = str(directory)
        previous = os.environ.get("PATH", "").split(os.pathsep)
        os.environ["PATH"] = os.pathsep.join(
            [value, *(p for p in previous if os.path.normcase(p) != os.path.normcase(value))]
        )
