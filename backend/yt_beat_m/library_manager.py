"""Machine-local selection of a portable library; never silently recreate data."""

import json
import threading
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from yt_beat_m.appearance import Appearance
from yt_beat_m.imports import ImportWorker
from yt_beat_m.library import Library, LibraryError, absolute_root


class LibraryManager:
    def __init__(self, preferences: Path):
        self.preferences = preferences
        self.library: Library | None = None
        self.worker: ImportWorker | None = None
        self.error: str | None = None
        self._mutex = threading.RLock()

    def restore(self) -> None:
        if not self.preferences.exists():
            return
        try:
            selected = json.loads(self.preferences.read_text(encoding="utf-8"))
            if isinstance(selected, dict) and "library_root" not in selected:
                return  # Only a setting was saved; no library was ever chosen.
            self.library = Library.open(selected["library_root"])
            if self.library.manifest["id"] != selected["library_id"]:
                self.library.close()
                self.library = None
                raise LibraryError("Le dossier mémorisé contient une autre bibliothèque.")
            self.worker = ImportWorker(self.library, trims_silence=self.trims_silence)
            self.worker.start()
        except (OSError, ValueError, KeyError, TypeError, LibraryError):
            if self.library:
                self.library.close()
                self.library = None
            self.error = (
                "La bibliothèque mémorisée est indisponible. Rebrancher le disque puis l’ouvrir."
            )

    def _read_preferences(self) -> dict:
        try:
            saved = json.loads(self.preferences.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return saved if isinstance(saved, dict) else {}

    def _save_preferences(self, **changes) -> None:
        self.preferences.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.preferences.with_name(f"preferences-{uuid4()}.tmp")
        try:
            temporary.write_text(
                json.dumps({**self._read_preferences(), **changes}), encoding="utf-8"
            )
            temporary.replace(self.preferences)
        finally:
            temporary.unlink(missing_ok=True)

    def trims_silence(self) -> bool:
        return self._read_preferences().get("trim_leading_silence") is not False

    def set_trims_silence(self, value: bool) -> None:
        with self._mutex:
            self._save_preferences(trim_leading_silence=value)

    def appearance(self) -> dict | None:
        """The saved theme, or None when it was never chosen or is unreadable."""
        try:
            saved = Appearance.model_validate(self._read_preferences().get("appearance"))
        except ValidationError:
            return None
        return saved.model_dump(exclude_none=True)

    def set_appearance(self, value: Appearance) -> None:
        with self._mutex:
            self._save_preferences(appearance=value.model_dump(exclude_none=True))

    def select(self, value: str, *, create: bool = False, name: str = "Ma bibliothèque") -> dict:
        with self._mutex:
            root = absolute_root(value)
            if self.library and self.library.root == root:
                if create:
                    raise LibraryError("Cette bibliothèque existe déjà ; utiliser Ouvrir.")
                if self.worker and self.worker.stopping.is_set():
                    self.worker.stop()
                    self.worker = ImportWorker(self.library, trims_silence=self.trims_silence)
                    self.worker.start()
                return self.library.summary()
            candidate = Library.create(root, name) if create else Library.open(root)
            try:
                summary = candidate.summary()
                candidate_worker = ImportWorker(candidate, trims_silence=self.trims_silence)
                if self.worker:
                    self.worker.stop()
                self._save_preferences(library_root=str(root), library_id=summary["id"])
            except Exception:
                candidate.close()
                raise
            previous = self.library
            self.library = candidate
            self.worker = candidate_worker
            self.worker.start()
            self.error = None
            if previous:
                previous.close()
            return summary

    def status(self) -> dict:
        with self._mutex:
            if self.library:
                try:
                    return {"library": self.library.summary(), "error": None}
                except LibraryError as exc:
                    return {"library": None, "error": str(exc)}
            return {"library": None, "error": self.error}

    @contextmanager
    def active(self):
        """Keep library selection stable for the duration of an operation."""
        with self._mutex:
            if self.library is None:
                raise LibraryError("Ouvrir une bibliothèque avant cette opération.")
            yield self.library

    def close(self) -> None:
        with self._mutex:
            if self.library:
                if self.worker:
                    self.worker.stop()
                    self.worker = None
                self.library.close()
                self.library = None
            self.error = None
