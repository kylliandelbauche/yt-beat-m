"""Resolve the desktop tools without changing the user's system PATH."""

import os
import sys
from pathlib import Path


def tools_directory() -> Path | None:
    if getattr(sys, "frozen", False) and sys.platform in {"darwin", "win32"}:
        return Path(sys.executable).resolve().parent / "tools"
    return None


def configure_tools() -> None:
    directory = tools_directory()
    if directory is None:
        return
    if sys.platform == "darwin":
        # Finder and a terminal must run the same tools, even with Homebrew or nvm.
        # Keep the macOS utilities available, including for the frozen yt-dlp child.
        os.environ["PATH"] = f"{directory}:/usr/bin:/bin:/usr/sbin:/sbin"
        os.environ.pop("NODE_OPTIONS", None)
        os.environ.pop("NODE_PATH", None)
    else:
        value = str(directory)
        previous = os.environ.get("PATH", "").split(os.pathsep)
        os.environ["PATH"] = os.pathsep.join(
            [value, *(p for p in previous if os.path.normcase(p) != os.path.normcase(value))]
        )
