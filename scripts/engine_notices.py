"""Copy the licenses of the frozen interpreter, its direct dependencies and the interface."""

import shutil
import sys
import sysconfig
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = (
    "fastapi",
    "mutagen",
    "numpy",
    "pillow",
    "platformdirs",
    "portalocker",
    "uvicorn",
    "pyinstaller",
    "yt-dlp",
    "yt-dlp-ejs",
)


def python_license():
    # Beside the standard library on Mac and Linux, at the installation root on Windows.
    folders = (Path(sysconfig.get_path("stdlib")), Path(sys.base_prefix))
    for folder in folders:
        if (folder / "LICENSE.txt").is_file():
            return folder / "LICENSE.txt"
    raise RuntimeError("Licence de Python introuvable.")


def copy_notices(output):
    shutil.copyfile(python_license(), output / "Python.txt")
    for package in PACKAGES:
        for path in distribution(package).files or ():
            if ".dist-info/" in path.as_posix() and path.name.startswith(("LICENSE", "COPYING")):
                shutil.copyfile(path.locate(), output / f"{package}-{path.stem}.txt")
    shutil.copyfile(ROOT / "LICENSE", output / "Beat-m-MIT.txt")
    for package in ("react", "react-dom", "scheduler"):
        shutil.copyfile(
            ROOT / f"frontend/node_modules/{package}/LICENSE", output / f"{package}.txt"
        )


if __name__ == "__main__":
    copy_notices(Path(sys.argv[1]))
