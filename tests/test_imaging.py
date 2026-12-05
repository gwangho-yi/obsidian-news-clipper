import io

from PIL import Image

from imaging import WEBP_MAX, encode_screenshot


def png_of(w: int, h: int) -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (w, h), "white").save(b, "PNG")
    return b.getvalue()


def test_encodes_webp_keeping_size():
    data, ext, mime = encode_screenshot(png_of(1312, 3240))
    assert (ext, mime) == (".webp", "image/webp")
    im = Image.open(io.BytesIO(data))
    assert im.format == "WEBP" and im.size == (1312, 3240)


def test_too_tall_for_webp_falls_back_to_jpeg():
    data, ext, mime = encode_screenshot(png_of(200, WEBP_MAX + 1))
    assert (ext, mime) == (".jpg", "image/jpeg")
    assert Image.open(io.BytesIO(data)).size == (200, WEBP_MAX + 1)
