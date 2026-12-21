"""Voice message recording (sounddevice/PortAudio) and playback (Kivy)."""

from __future__ import annotations

import contextlib
import ctypes.util
import functools
import logging
import threading
import uuid
import wave
from pathlib import Path

from .config import LIMITS, voice_dir
from .i18n import _

log = logging.getLogger(__name__)

SAMPLE_RATE = 22050
MAX_SECONDS = LIMITS["voice_record_seconds"][1]


@functools.cache
def _load_sounddevice():
    """Return ``(sounddevice module or None, error)``, importing once."""
    original = ctypes.util.find_library

    def find_library(name):
        found = original(name)
        if found is None and name == "portaudio":
            # Inside Flatpak, ldconfig does not list /app/lib. The FlatPark
            # package unpacks the same tree to /app/extra/child-time-keeper:
            # there PortAudio is in <prefix>/lib next to this app's
            # share/child-time-keeper/child_time_keeper.
            prefix = Path(__file__).resolve().parents[3]
            for lib in (Path("/app/lib"), prefix / "lib"):
                for cand in (lib / "libportaudio.so.2", lib / "libportaudio.so"):
                    if cand.exists():
                        return str(cand)
        return found

    ctypes.util.find_library = find_library
    try:
        import sounddevice
    except Exception as exc:  # noqa: BLE001 - OSError if PortAudio is missing
        log.warning("Recording is not available: %s", exc)
        return None, str(exc)
    finally:
        ctypes.util.find_library = original
    return sounddevice, ""


def recording_available() -> tuple[bool, str]:
    sd, error = _load_sounddevice()
    if sd is not None:
        return True, ""
    return False, _("Recording is not available: {problem}").format(problem=error)


class Recorder:
    def __init__(self):
        self._chunks: list[bytes] = []
        self._stream = None
        self._lock = threading.Lock()
        self.frames = 0

    @property
    def recording(self) -> bool:
        return self._stream is not None

    @property
    def seconds(self) -> float:
        return self.frames / SAMPLE_RATE

    def _callback(self, indata, frames, _time, _status):
        with self._lock:
            if self.frames < MAX_SECONDS * SAMPLE_RATE:
                self._chunks.append(bytes(indata))
                self.frames += frames

    def start(self) -> None:
        sd, error = _load_sounddevice()
        if sd is None:
            raise RuntimeError(error)
        self._chunks, self.frames = [], 0
        self._stream = sd.RawInputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="int16", callback=self._callback
        )
        self._stream.start()

    def stop(self) -> str | None:
        """Stop and save. Returns the file name inside voice_dir(), or None if empty."""
        if self._stream is None:
            return None
        try:
            self._stream.stop()
            self._stream.close()
        finally:
            self._stream = None
        with self._lock:
            data = b"".join(self._chunks)
        if len(data) < SAMPLE_RATE // 2:  # < 0.25 s
            return None
        voice_dir().mkdir(parents=True, exist_ok=True)
        name = f"{uuid.uuid4().hex[:12]}.wav"
        with wave.open(str(voice_dir() / name), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(SAMPLE_RATE)
            wav.writeframes(data)
        return name


_play_lock = threading.Lock()


def play(path: Path) -> None:
    """Play a recorded WAV file in the background, one message after another.

    Playback runs in its own thread with PortAudio: the UI (and with it the
    block countdown) must never wait for the audio system.
    """
    threading.Thread(target=_play, args=(Path(path),), daemon=True).start()


def _play(path: Path) -> None:
    sd, error = _load_sounddevice()
    if sd is None:
        log.warning("Cannot play %s: %s", path, error)
        return
    try:
        with wave.open(str(path), "rb") as w:
            if w.getsampwidth() != 2:
                log.warning("Cannot play %s: not 16-bit audio", path)
                return
            channels, rate = w.getnchannels(), w.getframerate()
            frames = w.readframes(w.getnframes())
        with (
            _play_lock,
            sd.RawOutputStream(
                samplerate=rate, channels=channels, dtype="int16"
            ) as out,
        ):
            out.write(frames)
    except Exception:
        log.exception("Cannot play %s", path)


def delete(file_name: str) -> None:
    with contextlib.suppress(OSError):
        (voice_dir() / file_name).unlink()


def delete_unused(keep: set[str]) -> None:
    """Delete the recordings that no voice message (and no undo) needs."""
    folder = voice_dir()
    if not folder.is_dir():
        return
    for path in folder.glob("*.wav"):
        if path.name not in keep:
            delete(path.name)
