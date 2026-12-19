"""Скачивает шрифты сайта с Google Fonts в assets/fonts/ и пишет assets/css/fonts.css

Запускается один раз (и повторно, если меняется набор шрифтов):
    python scripts/fetch_fonts.py

Google отдаёт переменные woff2-файлы по подмножествам символов (latin, cyrillic, ...).
Мы сохраняем нужные подмножества локально и переписываем @font-face на свои адреса,
сохраняя unicode-range: браузер по-прежнему грузит только те файлы, чьи символы
есть на странице. Пример: русская страница -> latin + cyrillic, узбекская -> latin.
"""

import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
FONTS_DIR = ROOT / "assets" / "fonts"
CSS_PATH = ROOT / "assets" / "css" / "fonts.css"

# Те же семейства и диапазоны начертаний, что использует tailwind.config.js
FAMILIES = (
    "Newsreader:ital,opsz,wght@0,6..72,400..600;1,6..72,400..600",
    "Inter:wght@400..600",
    "JetBrains+Mono:wght@400..600",
)
SUBSETS = ("latin", "latin-ext", "cyrillic", "cyrillic-ext")

# Современный UA, чтобы Google отдал woff2 с переменными осями и unicode-range
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

BLOCK_RE = re.compile(r"/\* (?P<subset>[\w-]+) \*/\s*@font-face \{(?P<body>.*?)\}", re.S)
PROP_RE = re.compile(r"\s*([\w-]+):\s*([^;]+);")


def fetch(url):
    """Тело ответа по адресу с «браузерным» User-Agent"""
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=60) as response:
        return response.read()


def font_face_blocks(css):
    """[(subset, {prop: value})] для каждого @font-face из CSS Google Fonts"""
    blocks = []
    for match in BLOCK_RE.finditer(css):
        props = dict(PROP_RE.findall(match.group("body")))
        blocks.append((match.group("subset"), props))
    return blocks


def local_name(family, style, weight, subset):
    """Имя файла вида newsreader-italic-400-600-cyrillic.woff2"""
    slug = family.lower().replace(" ", "-")
    weight_part = weight.replace(" ", "-")
    return f"{slug}-{style}-{weight_part}-{subset}.woff2"


def main():
    url = "https://fonts.googleapis.com/css2?" + "&".join(f"family={f}" for f in FAMILIES) + "&display=swap"
    css = fetch(url).decode("utf-8")
    FONTS_DIR.mkdir(parents=True, exist_ok=True)

    out = [
        "/* Шрифты сайта, скачанные с Google Fonts скриптом scripts/fetch_fonts.py.",
        "   Переменные woff2 по подмножествам символов: браузер грузит только нужные. */",
        "",
    ]
    downloaded = 0
    for subset, props in font_face_blocks(css):
        if subset not in SUBSETS:
            continue
        family = props["font-family"].strip("'\"")
        style = props.get("font-style", "normal")
        weight = props.get("font-weight", "400")
        src_match = re.search(r"url\(([^)]+)\)", props["src"])
        remote = src_match.group(1)
        name = local_name(family, style, weight, subset)
        target = FONTS_DIR / name
        if not target.exists():
            target.write_bytes(fetch(remote))
            downloaded += 1
        print(f"{name:55} {target.stat().st_size // 1024:4d} KB")
        out += [
            f"/* {family} — {subset} */",
            "@font-face {",
            f"  font-family: '{family}';",
            f"  font-style: {style};",
            f"  font-weight: {weight};",
            "  font-display: swap;",
            f"  src: url('../fonts/{name}') format('woff2');",
            f"  unicode-range: {props['unicode-range']};",
            "}",
            "",
        ]
    CSS_PATH.write_text("\n".join(out), encoding="utf-8", newline="\n")
    print(f"\n{downloaded} new file(s); wrote {CSS_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    sys.exit(main())
