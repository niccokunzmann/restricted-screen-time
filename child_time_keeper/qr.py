"""Render a QR code as a crisp Kivy texture (no Pillow needed)."""

from __future__ import annotations

import qrcode
from qrcode.constants import ERROR_CORRECT_M


def qr_matrix(data: str) -> list[list[bool]]:
    code = qrcode.QRCode(error_correction=ERROR_CORRECT_M, border=4)
    code.add_data(data)
    code.make(fit=True)
    return code.get_matrix()


def qr_texture(data: str):
    from kivy.graphics.texture import Texture

    matrix = qr_matrix(data)
    size = len(matrix)
    buf = bytearray()
    for row in reversed(matrix):  # Kivy textures start at the bottom
        for dark in row:
            buf += b"\x00\x00\x00" if dark else b"\xff\xff\xff"
    tex = Texture.create(size=(size, size), colorfmt="rgb")
    tex.blit_buffer(bytes(buf), colorfmt="rgb", bufferfmt="ubyte")
    tex.mag_filter = "nearest"
    tex.min_filter = "nearest"
    return tex
