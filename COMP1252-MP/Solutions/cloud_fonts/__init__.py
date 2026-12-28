"""Font assets shared by the local review app and standalone agreement report."""

from base64 import b64encode
from pathlib import Path

DIRECTORY = Path(__file__).parent
CSS = DIRECTORY / "typography.css"
LICENCE = DIRECTORY / "OFL.txt"
FONTS = tuple(DIRECTORY / name for name in (
    "dmsans.woff2", "dmmono.woff2", "prata.woff2", "prata-digits.woff2",
))


def embedded_css():
    """Keep a saved report portable, including the font licence."""
    css = CSS.read_text(encoding="utf-8")
    for font in FONTS:
        source = f'url("{font.name}")'
        if source not in css:
            raise ValueError(f"Missing font reference in {CSS.name}: {font.name}")
        payload = b64encode(font.read_bytes()).decode("ascii")
        css = css.replace(source, f'url("data:font/woff2;base64,{payload}")')
    return "/*\n" + LICENCE.read_text(encoding="utf-8") + "*/\n" + css
