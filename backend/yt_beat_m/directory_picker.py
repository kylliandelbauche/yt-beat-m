"""Native folder selection on the machine running the local engine."""

import json
import subprocess
import sys
import threading
import time

from yt_beat_m.library import LibraryBusyError, LibraryError

MAC_SCRIPT = """
activate
try
    return POSIX path of (choose folder with prompt "Choisir le dossier de bibliothèque Beat m")
on error number -128
    return ""
end try
"""
WINDOWS_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Windows.Forms
$dialog = New-Object System.Windows.Forms.FolderBrowserDialog
$dialog.Description = 'Choisir le dossier de bibliothèque Beat m'
$dialog.ShowNewFolderButton = $true
# Without an owner, a dialog started by the background engine may open behind Beat m.
$owner = New-Object System.Windows.Forms.Form -Property @{TopMost=$true; ShowInTaskbar=$false}
try {
    $path = $null
    if ($dialog.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) {
        $path = $dialog.SelectedPath
    }
    ConvertTo-Json -InputObject @{path=$path} -Compress
} finally {
    $dialog.Dispose()
    $owner.Dispose()
}
"""

WINDOWS_FILE_SCRIPT = (
    WINDOWS_SCRIPT.replace(
        "System.Windows.Forms.FolderBrowserDialog", "System.Windows.Forms.OpenFileDialog"
    )
    .replace(
        "$dialog.Description = 'Choisir le dossier de bibliothèque Beat m'",
        "$dialog.Title = 'Choisir un fichier pour Beat m'",
    )
    .replace(
        "$dialog.ShowNewFolderButton = $true",
        "$dialog.Multiselect = $false\n$dialog.CheckFileExists = $true\n$dialog.Filter = 'FILTER'",
    )
    .replace("$dialog.SelectedPath", "$dialog.FileName")
)


def _desktop_dialog(command: list[str], closing: threading.Event, options: dict) -> str:
    """Reap just this picker when the desktop window or its parent pipe closes."""
    if closing.is_set():
        return ""
    with subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        encoding="utf-8",
        **options,
    ) as dialog:
        deadline = time.monotonic() + 300
        try:
            while not closing.is_set():
                try:
                    output, _ = dialog.communicate(timeout=0.25)
                except subprocess.TimeoutExpired:
                    if time.monotonic() >= deadline:
                        raise
                    continue
                if dialog.returncode:
                    raise subprocess.CalledProcessError(dialog.returncode, command)
                return output
            return ""
        finally:
            if dialog.poll() is None:
                dialog.kill()


class DirectoryPicker:
    def __init__(
        self,
        system: str | None = None,
        *,
        audio: bool = False,
        image: bool = False,
        closing: threading.Event | None = None,
    ):
        self.system = system or sys.platform
        self.audio = audio
        self.image = image
        self._closing = closing
        self._lock = threading.Lock()

    def choose(self) -> str | None:
        if not self._lock.acquire(blocking=False):
            raise LibraryBusyError("Une fenêtre de sélection de dossier est déjà ouverte.")
        try:
            if self.system == "darwin":
                script = MAC_SCRIPT
                if self.audio:
                    script = script.replace(
                        'choose folder with prompt "Choisir le dossier de bibliothèque Beat m"',
                        'choose file with prompt "Choisir un MP3 pour le morceau" '
                        'of type {"public.mp3"}',
                    )
                if self.image:
                    script = script.replace(
                        'choose folder with prompt "Choisir le dossier de bibliothèque Beat m"',
                        'choose file with prompt "Choisir une pochette pour le son" '
                        'of type {"public.jpeg", "public.png"}',
                    )
                command = ["/usr/bin/osascript", "-e", script]
            elif self.system == "win32":
                script = WINDOWS_SCRIPT
                if self.audio or self.image:
                    file_filter = (
                        "Images JPEG et PNG|*.jpg;*.jpeg;*.png" if self.image else "Audio MP3|*.mp3"
                    )
                    script = WINDOWS_FILE_SCRIPT.replace("FILTER", file_filter)
                command = [
                    "powershell.exe",
                    "-NoLogo",
                    "-NoProfile",
                    "-NonInteractive",
                    "-STA",
                    "-Command",
                    script,
                ]
            else:
                if self.image:
                    raise LibraryError("Le sélecteur de pochette est disponible sur Mac.")
                if self.audio:
                    raise LibraryError("Le sélecteur de MP3 est disponible sur Mac.")
                raise LibraryError(
                    "Sélecteur natif disponible sur Mac et Windows. Tu peux saisir le chemin."
                )
            options = (
                {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
                if self.system == "win32"
                else {}
            )
            try:
                if self._closing is not None:
                    output = _desktop_dialog(command, self._closing, options)
                    if self._closing.is_set():
                        return None
                else:
                    output = subprocess.run(
                        command,
                        stdin=subprocess.DEVNULL,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        check=True,
                        timeout=300,
                        **options,
                    ).stdout
                path = (
                    json.loads(output)["path"]
                    if self.system == "win32"
                    else output.removesuffix("\n")
                )
                if path is not None and not isinstance(path, str):
                    raise ValueError("Invalid folder result")
                return path or None
            except subprocess.TimeoutExpired as exc:
                raise LibraryError(
                    "La sélection de dossier a expiré. Réessaie ou saisis le chemin."
                ) from exc
            except (OSError, subprocess.CalledProcessError, ValueError, KeyError, TypeError) as exc:
                raise LibraryError(
                    "Impossible d’ouvrir le sélecteur de dossiers. Réessaie ou saisis le chemin."
                ) from exc
        finally:
            self._lock.release()
