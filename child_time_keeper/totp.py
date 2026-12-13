"""Authenticator (TOTP) helpers on top of pyotp.

pyotp does the RFC 6238 work. The only addition here is replay protection:
pyotp's verify() returns a bool, but we need the matched time step so a code
that was accepted once cannot be used again.
"""

from __future__ import annotations

import datetime
import re
import time

import pyotp
from pyotp.utils import strings_equal

CODE_RE = re.compile(r"^\d{6}$")
_LABEL_UNSAFE = re.compile(r"[^A-Za-z0-9 ._@()+-]")  # ':' is reserved in otpauth labels


def new_secret() -> str:
    return pyotp.random_base32(32)


def totp(secret: str, now: float | None = None) -> str:
    return pyotp.TOTP(secret).at(time.time() if now is None else now)


def verify(secret: str, code: str, now: float | None = None,
           window: int = 1, last_step: int = -1) -> int | None:
    """Return the matched time step (newer than ``last_step``) or None."""
    code = (code or "").strip()
    if not CODE_RE.match(code):
        return None
    otp = pyotp.TOTP(secret)
    current = otp.timecode(otp_datetime(now))
    for step in range(current - window, current + window + 1):
        if step > last_step and strings_equal(otp.generate_otp(step), code):
            return step
    return None


def otp_datetime(now: float | None) -> datetime.datetime:
    # timezone-aware, so pyotp does not round-trip through local time (DST)
    return datetime.datetime.fromtimestamp(time.time() if now is None else now,
                                           tz=datetime.timezone.utc)


def clean_label(text: str) -> str:
    return _LABEL_UNSAFE.sub("", text).strip()


def provisioning_uri(secret: str, account: str, issuer: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=clean_label(account),
                                               issuer_name=clean_label(issuer))


def format_secret(secret: str) -> str:
    return " ".join(secret[i:i + 4] for i in range(0, len(secret), 4))
