"""Undo for changes in the settings that could not be taken back otherwise.

Before such a change (remove a session or a voice message, import settings,
register a session, save the options), the settings screen stores a snapshot.
"Undo" puts the last snapshot back. Voice recordings that were removed stay on
disk while a snapshot still needs them.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import Settings

LIMIT = 20


@dataclass(frozen=True)
class Snapshot:
    label: str  # what the undo takes back, e.g. "remove session 'Gaming'"
    data: dict


class UndoStack:
    def __init__(self) -> None:
        self._snapshots: list[Snapshot] = []

    def __bool__(self) -> bool:
        return bool(self._snapshots)

    def push(self, label: str, settings: Settings) -> None:
        self._snapshots.append(Snapshot(label, settings.model_dump()))
        del self._snapshots[:-LIMIT]

    def drop_last(self) -> None:
        """Forget the last snapshot, for a change that did not happen."""
        if self._snapshots:
            self._snapshots.pop()

    @property
    def label(self) -> str | None:
        return self._snapshots[-1].label if self._snapshots else None

    def undo(self, settings: Settings) -> str | None:
        """Put the last snapshot back into ``settings`` (in place).

        Authenticator codes used since the snapshot stay used, so undo never
        makes an old code valid again. Returns the label, or None.
        """
        if not self._snapshots:
            return None
        snap = self._snapshots.pop()
        old = Settings.parse(snap.data)
        used = {s.unlock_secret: s.last_unlock_step for s in settings.sessions}
        for s in old.sessions:
            s.last_unlock_step = max(s.last_unlock_step, used.get(s.unlock_secret, -1))
        if old.settings_secret == settings.settings_secret:
            old.last_settings_step = max(
                old.last_settings_step, settings.last_settings_step
            )
        for field in Settings.model_fields:
            setattr(settings, field, getattr(old, field))
        return snap.label

    def voice_files(self) -> set[str]:
        """Recordings that an undo could bring back."""
        return {
            m["file"] for snap in self._snapshots for m in snap.data["voice_messages"]
        }

    def clear(self) -> None:
        self._snapshots.clear()
