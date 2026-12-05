"""Re-encode node screenshots (PNG from Chrome) into a smaller format."""

from __future__ import annotations

import io

from PIL import Image

QUALITY = 80
WEBP_MAX = 16383  # WebP's hard limit per side, in pixels


def encode_screenshot(png: bytes) -> tuple[bytes, str, str]:
    """Return (bytes, file extension, MIME type).

    WebP at quality 80 is ~1/5 of the PNG at the same resolution. Very long
    articles can exceed WebP's 16383 px limit; those fall back to JPEG.
    """
    im = Image.open(io.BytesIO(png)).convert("RGB")
    out = io.BytesIO()
    if max(im.size) <= WEBP_MAX:
        im.save(out, "WEBP", quality=QUALITY, method=4)
        return out.getvalue(), ".webp", "image/webp"
    im.save(out, "JPEG", quality=QUALITY, optimize=True)
    return out.getvalue(), ".jpg", "image/jpeg"
