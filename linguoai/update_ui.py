"""Update-Abfrage der Desktop-App. Alle Dialoge laufen im Tk-Hauptthread."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
import webbrowser
from collections.abc import Callable, Mapping
from pathlib import Path
from tkinter import messagebox

import ttkbootstrap as ttk

from . import __version__
from .i18n import current_language, switch_text
from .settings import load_settings, save_settings
from .update_client import Release, latest_release, version_key
from .update_install import prepare_update


def _t(text: str) -> str:
    return switch_text(text, current_language())


class UpdatePanel:
    def __init__(
        self,
        parent: ttk.Frame,
        project: Path | None,
        settings: Mapping[str, object],
        busy: Callable[[], bool],
    ) -> None:
        self.project = project
        self.busy = busy
        self.automatic = tk.BooleanVar(
            parent, value=settings.get("check_updates_on_start") is not False
        )
        self.skipped = settings.get("skipped_update", "")
        self.pending = False
        self.ready = ""
        self.frame = ttk.Frame(parent)
        self.action = ttk.Button(
            self.frame, text="Nach Updates suchen", command=self.check, bootstyle="primary-outline"
        )
        self.action.pack(side=tk.LEFT)
        self.toggle = ttk.Checkbutton(
            self.frame, text="Beim Start prüfen", variable=self.automatic, command=self._save
        )
        self.toggle.pack(side=tk.RIGHT, padx=(8, 0))
        if self.automatic.get():
            self.frame.after(1800, lambda: self.check(automatic=True))

    def preferences(self) -> dict[str, object]:
        return {"check_updates_on_start": self.automatic.get(), "skipped_update": self.skipped}

    def _save(self) -> None:
        save_settings({**load_settings(), **self.preferences()})

    def check(self, *, automatic: bool = False) -> None:
        if self.pending or (automatic and not self.automatic.get()):
            return
        if self.ready:
            if not automatic:
                self._show_ready()
            return
        self._background(
            "Suche nach Updates …",
            latest_release,
            lambda release: self._offer(release, automatic),
        )

    def _background(
        self,
        label: str,
        task: Callable[[], Release],
        finish: Callable[[Release | None], None],
    ) -> None:
        self.pending = True
        self.action.configure(state=tk.DISABLED, text=_t(label))
        results: queue.SimpleQueue[Release | None] = queue.SimpleQueue()

        def worker() -> None:
            try:
                results.put(task())
            except Exception:
                # Auch ein fehlgeschlagenes Update darf den Videostart nicht blockieren.
                results.put(None)

        def poll() -> None:
            if self.busy() or results.empty():
                self.frame.after(250, poll)
                return
            self.pending = False
            self.action.configure(state=tk.NORMAL, text=_t("Nach Updates suchen"))
            finish(results.get_nowait())

        threading.Thread(target=worker, daemon=True, name="LinguoAI-Update").start()
        self.frame.after(100, poll)

    def _offer(self, release: Release | None, automatic: bool) -> None:
        if automatic and not self.automatic.get():
            return
        if release is None:
            if not automatic:
                messagebox.showwarning(
                    _t("Updates"),
                    _t("Die Update-Prüfung ist gerade nicht möglich."),
                    parent=self.frame,
                )
            return
        if version_key(release.version) <= version_key(__version__):
            if not automatic:
                messagebox.showinfo(
                    _t("Updates"),
                    _t("LinguoAI {version} ist aktuell.").format(version=__version__),
                    parent=self.frame,
                )
            return
        if automatic and self.skipped == release.version:
            return
        headline = _t("LinguoAI {latest} ist verfügbar. Du verwendest {current}.").format(
            latest=release.version, current=__version__
        )
        question = (
            _t("Update herunterladen und beim nächsten Start aktivieren?")
            if self.project is not None
            else _t("Die neue Version auf GitHub öffnen?")
        )
        note = _t(
            "Nein überspringt diese Version. Du kannst jederzeit manuell nach Updates suchen."
        )
        if not messagebox.askyesno(
            _t("Update verfügbar"),
            f"{headline}\n\n{question}\n\n{note}",
            default=messagebox.NO,
            parent=self.frame,
        ):
            self.skipped = release.version
            self._save()
            return
        if self.project is None:
            self._open_release(release)
            return
        project = self.project

        def download() -> Release:
            prepare_update(project, release)
            return release

        self._background(
            "Update wird heruntergeladen …",
            download,
            lambda result: self._prepared(release, result is not None),
        )

    def _prepared(self, release: Release, success: bool) -> None:
        if success:
            self.ready = release.version
            self._show_ready()
            return
        text = _t("Das Update konnte nicht vorbereitet werden. Deine Version bleibt erhalten.")
        if messagebox.askyesno(
            _t("Updates"),
            text + "\n\n" + _t("Download auf GitHub öffnen?"),
            default=messagebox.NO,
            parent=self.frame,
        ):
            self._open_release(release)

    def _show_ready(self) -> None:
        messagebox.showinfo(
            _t("Update bereit"),
            _t("LinguoAI {version} ist bereit. Öffne die App erneut über start.bat.").format(
                version=self.ready
            ),
            parent=self.frame,
        )

    def _open_release(self, release: Release) -> None:
        try:
            if webbrowser.open_new(release.page_url):
                return
        except (OSError, webbrowser.Error):
            pass
        messagebox.showwarning(
            _t("Updates"),
            _t("GitHub konnte nicht geöffnet werden.") + "\n" + release.page_url,
            parent=self.frame,
        )
