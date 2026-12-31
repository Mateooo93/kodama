"""Scene-specific colors, with optional color filters."""

from colorsys import hls_to_rgb, rgb_to_hls
from functools import lru_cache

from .halo import ramp

# Six stops per scene: shadow, reflection, body, accent, edge, highlight.
SCHEMES = {
    "eclipse": "231c50 354cbe 23bacc 9872ff ff698d ffe596",
    "halo": "161329 5b268f a649a4 28dac8 f8a966 fff5d3",
    "stereo": "141537 5832bd 168bdd 22dfc3 f792cf fff6ce",
    "dusk": "291d4a 5753ac ef8a83 eaa86b a388ed ffdcd6",
    "steady": "24173b 9a385b f47b45 ffb464 58caba fbe0ba",
    "prism": "120f36 362493 6451ed c04df9 ff677c ffe8b6",
    "saturn": "181336 344b9a 5582be e18567 f6c069 fff2dc",
    "vortex": "130e2e 5330a1 2277d9 24dcd4 ff79ac fff2bf",
    "singularity": "160e30 422984 9155d8 f77950 fbc553 fff7cc",
    "rush": "17143b 3d3abd bd49bd 38dded fa54a0 fff396",
    "phoenix": "210d4e 7734de ea3297 ff5031 ffae39 fff8be",
    "nebula": "0e112f 254995 4174da a55fdf 39e0ce ffe29a",
    "rain": "0c1531 164863 229f9a 8f84f9 f3b095 fff4c7",
}
# The filter rotates the whole color wheel and adds a light wash. It never
# replaces the individual hues with a single tint, even on monochrome art.
FILTERS = {
    "natural": (0, (0, 0, 0), 0),
    "violet": (34, (139, 90, 232), 0.16),
    "mint": (-48, (45, 222, 174), 0.16),
    "amber": (104, (255, 151, 48), 0.17),
}


class Field(list):
    """The center ramp also works for plain text and fixed UI accents."""

    def __init__(self, ramps):
        super().__init__(ramps[len(ramps) // 2])
        self.ramps = ramps


def vivid(rgb):
    """Raise middle values while retaining color contrast and highlight detail."""
    peak = max(rgb)
    if not peak:
        return rgb
    # A soft shoulder preserves headroom near white. Boost chroma after
    # interpolation, where mixing adjacent colors can leave a muddy band.
    value = peak / 255
    bright = peak * (1 + 0.89 * (1 - value))
    # Lift the secondary channel on dark, saturated blues and violets.
    # This keeps sparse dots legible without pushing highlights to white.
    minimum = min(rgb)
    low = minimum / peak
    floor = low * (0.73 + 0.27 * low)
    span = peak - minimum
    if not span:
        return (round(bright),) * 3
    return tuple(
        round(bright * (floor + (1 - floor) * ((v - minimum) / span) ** 0.74))
        for v in rgb
    )


@lru_cache(maxsize=48)
def palette(name, lens, *, visual=False):
    if lens.startswith("classic-"):
        return classic(name, lens, visual=visual)
    angle, wash, weight = FILTERS[lens]
    if visual:
        weight *= 0.55
    if visual and name == "prism":
        # A cool base with a warm crest. Give the lower register a distinct
        # color from the airy outer columns, even with a filter applied.
        angle -= 38
    ramps = []
    for variant in range(-5, 6):
        stops = []
        for i, hexcode in enumerate(SCHEMES[name].split()):
            base = bytes.fromhex(hexcode)
            h, l, s = rgb_to_hls(*(ch / 255 for ch in base))
            rgb = hls_to_rgb((h + (angle + variant * 11) / 360) % 1, l, s)
            stops.append(
                tuple(
                    round((1 - weight) * 255 * v + weight * t * l)
                    for v, t in zip(rgb, wash)
                )
            )
        ramps.append(ramp(stops, 38, vivid if visual else None))
        if variant == 0:
            background = ramp(stops, 48, vivid if visual else None)
    return Field(ramps), background


# The original spectrum used five stops. Halo and Saturn have their own
# six-stop gradients, shared with the original renderers.
CLASSIC = (
    ("353963", "675be0", "b97bff", "ff818f", "ffe2a9"),
    ("1e3c4e", "157d9b", "29ccb6", "94f799", "f2ffc2"),
    ("502c37", "a83845", "fb5a33", "ffad44", "fff4d0"),
)


@lru_cache(maxsize=36)
def classic(name, lens, *, visual=False):
    from . import halo, saturn

    index = ("classic-violet", "classic-mint", "classic-amber").index(lens)
    stops = halo.RAMPS[index]
    fill = stops
    if name == "saturn":
        stops = fill = saturn.COLORS[index]
    elif name in ("eclipse", "stereo", "dusk", "steady", "prism"):
        stops = [bytes.fromhex(code) for code in CLASSIC[index]]
    grade = vivid if visual else None
    return ramp(stops, 38, grade), ramp(fill, 48, grade)
