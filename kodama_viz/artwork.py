"""Extract a high-contrast terminal palette without blocking audio capture."""

import colorsys
from functools import lru_cache
from http.client import HTTPException, HTTPSConnection
from io import BytesIO
from pathlib import Path
from threading import Thread
from urllib.parse import unquote, urlsplit

from .halo import ramp

LIMIT = 5 * 1024 * 1024
# Player metadata is untrusted. Only request public cover hosts, without redirects.
HOSTS = (
    "i.scdn.co",
    "image-cdn-ak.spotifycdn.com",
    "i.ytimg.com",
    "lh3.googleusercontent.com",
    "is1-ssl.mzstatic.com",
    "f4.bcbits.com",
)


def read_cover(url):
    loc = urlsplit(url)
    if loc.scheme == "file" and not loc.netloc:
        path = Path(unquote(loc.path))
        if not path.is_absolute() or not path.is_file():
            return None
        with path.open("rb") as f:
            data = f.read(LIMIT + 1)
    elif loc.scheme == "https" and loc.netloc in HOSTS:
        client = HTTPSConnection(loc.netloc, timeout=3)
        try:
            client.request("GET", loc.path + ("?" + loc.query if loc.query else ""))
            response = client.getresponse()
            if response.status != 200:
                return None
            data = response.read(LIMIT + 1)
        finally:
            client.close()
    else:
        return None
    return data if len(data) <= LIMIT else None


def stops(image):
    # Favor colors that cover a meaningful area and stand out from black borders.
    image.thumbnail((64, 64))
    swatches = image.convert("RGB").quantize(12).convert("RGB").getcolors()
    ranked = []
    for count, rgb in swatches:
        hue, light, sat = colorsys.rgb_to_hls(*(ch / 255 for ch in rgb))
        score = count**0.6 * (0.06 + sat) * (0.06 + light * (1 - light))
        ranked.append((score, hue, sat))
    score, hue, sat = max(ranked)

    def contrast(swatch):
        weight, other, _ = swatch
        distance = abs((hue - other + 0.5) % 1 - 0.5)
        return weight * distance

    accent = max(ranked, key=contrast)
    other = accent[1] if contrast(accent) > score * 0.035 else hue + 0.09
    if sat < 0.08:
        # Keep monochrome covers silver, with a slight cool tint.
        hue, other, sat = 0.62, 0.55, 0.13
    else:
        sat = max(0.56, sat)

    def rgb(h, l):
        return tuple(round(255 * c) for c in colorsys.hls_to_rgb(h % 1, l, sat))

    return (
        rgb(hue, 0.065),
        rgb(hue, 0.23),
        rgb(hue, 0.46),
        rgb(hue, 0.64),
        rgb(other, 0.75),
        rgb(other, 0.94),
    )


@lru_cache(maxsize=12)
def load(url):
    from PIL import Image

    data = read_cover(url)
    if not data:
        return None
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as im:
            if im.width * im.height > 16_000_000:
                return None
            colors = stops(im)
            return ramp(colors, 38), ramp(colors, 48)
    except Image.DecompressionBombError:
        return None


class Covers:
    def __init__(self):
        self.worker = None
        self.result = ("", None)

    def _fetch(self, url):
        try:
            palette = load(url)
        except (ImportError, OSError, HTTPException, ValueError, SyntaxError):
            palette = None
        self.result = (url, palette)

    def get(self, url):
        if not isinstance(url, str) or not url:
            return None
        previous, palette = self.result
        if previous == url:
            return palette
        if not self.worker or not self.worker.is_alive():
            self.worker = Thread(target=self._fetch, args=(url,), daemon=True)
            self.worker.start()
        return None
