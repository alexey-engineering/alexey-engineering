"""Keep the profile README in step with the portfolio and with GitHub.

It redraws these files and nothing else, each one for computers and for phones:
  assets/projects*.svg, the moving row of project cards published in the portfolio,
      and their links between the "projects" markers in README.md
  assets/toolkit*.svg, the pixel computer, with today's GitHub numbers

Everything is read and checked before the first file is written, so a failed request
leaves the README as it was. Uses only the standard library.
"""
import html
import json
import os
import re
import sys
import unicodedata
import urllib.request
from collections import Counter
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USER = "alexey-engineering"
HIDDEN = {USER, "portfolio"}
PORTFOLIO = f"https://raw.githubusercontent.com/{USER}/portfolio/main/index.html"
SHOWN = 12  # most cards in the moving row, newest first; the portfolio has them all
HOLD, SLIDE = 3.4, .8  # seconds that the row rests on a card, and that it takes to reach the next
COLORS = {"health": "#006f94", "society": "#b71f33"}
OTHER = "#7b3ebd"
CALM = "@media(prefers-reduced-motion:reduce){*{animation:none!important}}"
GLYPHS = json.loads((ROOT / "scripts/glyphs.json").read_text(encoding="utf-8"))


def fetch(url):
    headers = {"User-Agent": "readme-updater"}
    if os.environ.get("GITHUB_TOKEN") and url.startswith("https://api.github.com/"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as reply:
        return reply.read().decode("utf-8")


# ---- text as outlines: an SVG shown by GitHub cannot load the website's fonts ----
def glyph(char, font):
    return GLYPHS[font].get(char) or GLYPHS[font]["?"]


def width(text, size, font="body"):
    return sum(glyph(c, font)[0] for c in text) * size / 1000


def write(text, x, y, size, font="body", color="#000", anchor="start"):
    x -= {"start": 0, "middle": .5, "end": 1}[anchor] * width(text, size, font)
    path, at = "", 0
    for char in text:
        advance, outline = glyph(char, font)
        path += shift(outline, at)
        at += advance
    return f'<path fill="{color}" transform="translate({x:.1f} {y:.1f}) scale({size / 1000:g})" d="{path}"/>'


def shift(outline, by):
    """Move one letter to the right, so that a whole line is a single shape."""
    def move(found):
        command, numbers = found[1], re.findall(r"-?\d+", found[2])
        if command != "V":
            step = 1 if command == "H" else 2
            numbers[::step] = [str(int(n) + by) for n in numbers[::step]]
        return command + " ".join(numbers).replace(" -", "-")
    return re.sub(r"([A-Z])([^A-Z]*)", move, outline)


def wrap(text, size, limit, lines, font="body"):
    out, words = [""], text.split()
    for word in words:
        longer = (out[-1] + " " + word).strip()
        if out[-1] and width(longer, size, font) > limit:
            out.append(word)
        else:
            out[-1] = longer
    if len(out) > lines:
        out = out[:lines]
        out[-1] += "…"
    for i, line in enumerate(out):  # also covers one endless word
        while width(line, size, font) > limit:
            line = line.rstrip("…")[:-1].rstrip() + "…"
        out[i] = line
    return out


# ---- project cards ----
class Cards(HTMLParser):
    """Reads the cards that the portfolio keeps between its "projects" markers."""

    def __init__(self):
        super().__init__()
        self.cards, self.field = [], None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "article":
            self.cards.append({"type": attrs.get("data-type") or "", "figure": "", "title": "",
                               "description": "", "tags": [], "url": ""})
        elif tag == "div" and attrs.get("class") == "thumb":
            self.field = "figure"
        elif tag in ("h3", "p"):
            self.field = {"h3": "title", "p": "description"}[tag]
        elif tag == "span":
            self.cards[-1]["tags"].append("")
            self.field = "tags"
        elif tag == "a":
            self.cards[-1]["url"] = attrs.get("href") or ""

    def handle_endtag(self, tag):
        self.field = None

    def handle_data(self, data):
        if self.field == "tags":
            self.cards[-1]["tags"][-1] += data
        elif self.field:
            self.cards[-1][self.field] += data


def read_cards(page):
    block = re.search(r"<!-- projects:start -->(.*?)<!-- projects:end -->", page, re.S)
    parser = Cards()
    parser.feed(block[1] if block else "")
    for card in parser.cards:
        if not (card["title"] and card["description"]
                and re.fullmatch(rf"https://github\.com/{USER}/[\w.-]+", card["url"])):
            sys.exit(f"unexpected project card in the portfolio, nothing was changed: {card}")
    if not parser.cards:
        sys.exit("no project cards found in the portfolio, nothing was changed")
    return parser.cards[:SHOWN]


SPARK = "M2 0h1v2h2v1h-2v2h-1v-2h-2v-1h2z"
TWINKLE = (".s{animation:s 3.2s step-end infinite}"
           "@keyframes s{0%{opacity:0}20%{opacity:.5}35%{opacity:1}65%{opacity:.5}80%{opacity:0}}")


def draw_card(card):
    """One card, 400 x 316."""
    color = COLORS.get(card["type"], OTHER)
    size = 56
    while width(card["figure"], size, "display") > 300:
        size -= 2
    out = ['<rect x="9" y="9" width="388" height="304" rx="16"/>',
           '<rect x="2.5" y="2.5" width="388" height="304" rx="16" fill="#fff" stroke="#000" stroke-width="3"/>',
           f'<path d="M4 100V18.5a14.5 14.5 0 0 1 14.5-14.5H374.5a14.5 14.5 0 0 1 14.5 14.5V100z" fill="{color}"/>',
           '<path d="M3 100H390" stroke="#000" stroke-width="3"/>',
           write(card["figure"], 196.5, 52 + size * .35, size, "display", "#fff", "middle")]
    for x, y, scale, delay in ((34, 24, 3, 0), (66, 66, 2, 1.1), (340, 58, 3, 1.9), (318, 22, 2, .6)):
        out.append(f'<g class="s" style="animation-delay:-{delay}s"><path transform="translate({x} {y}) '
                   f'scale({scale})" fill="#fff" d="{SPARK}" shape-rendering="crispEdges"/></g>')
    size = 23
    while size > 17 and width(card["title"], size, "display") > 350:
        size -= 1
    out.append(write(wrap(card["title"], size, 350, 1, "display")[0], 22, 137, size, "display"))
    for i, line in enumerate(wrap(card["description"], 16, 348, 4)):
        out.append(write(line, 22, 164 + i * 22, 16))
    x = 22
    for tag in card["tags"]:
        wide = width(tag, 13, "bold") + 18
        if x + wide > 376:
            break
        out.append(f'<rect x="{x:.1f}" y="262" width="{wide:.1f}" height="26" rx="6" fill="#fff" stroke="#000" '
                   f'stroke-width="2"/>{write(tag, x + 9, 279.5, 13, "bold")}')
        x += wide + 8
    return "".join(out)


def draw_row(cards, visible):
    """All the cards in a row that rests on each one, moves on and starts over without a jump.

    Every length and time comes from the number of cards, so adding one needs no change here.
    """
    count, step, left = len(cards), 424, 15
    wide = 860 if visible == 2 else 430
    total, moving = count * (HOLD + SLIDE), count > visible
    css, row, dots = "", "", ""
    for i, card in enumerate(cards):
        row += f'<g id="c{i}" transform="translate({i * step})">{draw_card(card)}</g>'
    if moving:
        for i in range(visible):  # the first cards again, to close the circle
            row += f'<use href="#c{i % count}" x="{count * step}"/>'
        stops = marks = ""
        for i in range(count):
            rest, go = i / count * 100, (i * (HOLD + SLIDE) + HOLD) / total * 100
            ease = "animation-timing-function:cubic-bezier(.65,0,.35,1)"
            stops += f"{rest:.3f}%{{transform:translateX({-i * step}px)}}{go:.3f}%{{transform:translateX({-i * step}px);{ease}}}"
            # the mark changes halfway through the slide that brings its card
            marks += f"{max(0, i * (HOLD + SLIDE) - SLIDE / 2) / total * 100:.3f}%{{transform:translateX({i * 16}px)}}"
        marks += f"{(total - SLIDE / 2) / total * 100:.3f}%{{transform:translateX(0)}}"
        css = (f".row{{animation:row {total:.1f}s linear infinite}}@keyframes row{{{stops}100%{{transform:translateX({-count * step}px)}}}}"
               f".dot{{animation:dot {total:.1f}s step-end infinite}}@keyframes dot{{{marks}}}")
        start = wide - 34 - count * 16 if visible == 2 else 24
        y = 45 if visible == 2 else 84
        for i in range(count):
            dots += f'<rect x="{start + i * 16}" y="{y}" width="10" height="10" fill="#fff" stroke="#000" stroke-width="2"/>'
        dots += f'<rect class="dot" x="{start}" y="{y}" width="10" height="10" fill="#7b3ebd" stroke="#000" stroke-width="2"/>'
    top = 82 if visible == 2 or not moving else 110
    if not moving and visible == 2:
        left = (wide - 12 - (count * step - 24)) / 2
    tall = top + 334
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wide} {tall + 10}" role="img" aria-label="Selected work">'
            f'<style>{TWINKLE}{css}{CALM}</style>{panel(wide, tall)}'
            f'<clipPath id="w"><rect x="4" y="{top - 4}" width="{wide - 15}" height="330"/></clipPath>'
            f'{write("Selected work", 24, 59, 36, "display")}{dots}'
            f'<g clip-path="url(#w)"><g transform="translate({left:g} {top})"><g class="row">{row}</g></g></g></svg>\n')


def panel(wide, tall):
    """The white box with a black border and a hard shadow that holds every section."""
    return (f'<rect x="9" y="9" width="{wide - 11}" height="{tall - 2}" rx="18"/><rect x="2" y="2" width="{wide - 11}" '
            f'height="{tall - 2}" rx="18" fill="#fff" stroke="#000" stroke-width="3"/>')


def list_links(cards):
    links = (f'<a href="{html.escape(c["url"])}">{html.escape(c["title"]).replace(" ", "&nbsp;")}</a>' for c in cards)
    return "\n" + " ·\n".join(links) + "\n"


# ---- toolkit: the cats and the tools are ready in scripts/toolkit*.svg, the screen is written here ----
FONT = {"-": "0808080808", ".": "0060600000", ">": "4122140800", "+": "08083e0808", "#": "147f147f14",
        "_": "4040404040", "0": "3e5149453e", "1": "00427f4000", "2": "4261514946", "3": "2141454b31",
        "4": "1814127f10", "5": "2745454539", "6": "3c4a494930", "7": "0171090503", "8": "3649494936",
        "9": "064949291e", "A": "7e1111117e", "B": "7f49494936", "C": "3e41414122", "D": "7f4141221c",
        "E": "7f49494941", "F": "7f09090901", "G": "3e4149497a", "H": "7f0808087f", "I": "00417f4100",
        "J": "2040413f01", "K": "7f08142241", "L": "7f40404040", "M": "7f020c027f", "N": "7f0408107f",
        "O": "3e4141413e", "P": "7f09090906", "Q": "3e4151215e", "R": "7f09192946", "S": "4649494931",
        "T": "01017f0101", "U": "3f4040403f", "V": "1f2040201f", "W": "3f4038403f", "X": "6314081463",
        "Y": "0708700807", "Z": "6151494543"}
SKY, LILAC, ROSE, GREY = "#4cc2ff", "#c9a6ff", "#ff4058", "#a3a3a3"
LOOP, FRAMES, TYPING = 18, 144, 36  # seconds, frames, and frames that the cat types on each page


def pixels(text, x, y, size):
    path = ""
    for char in text:
        bits = FONT.get(char)
        for col in range(5 if bits else 0):
            column = int(bits[col * 2:col * 2 + 2], 16)
            for row in range(7):
                if column >> row & 1:
                    path += f"M{x + col * size} {y + row * size}h{size}v{size}h-{size}z"
        x += 6 * size
    return path


def draw_screen(stats):
    followers = stats["followers"]
    name = re.findall(r"[^-_]+[-_]?|[-_]", stats["latest"])
    lines = [""]
    for part in name:
        if lines[-1] and len(lines[-1] + part) > 18:
            lines.append("")
        lines[-1] += part
    pages = [
        [((">" + USER.upper())[:19], 4, 4, "#fff", 1), (followers, 4, 15, SKY, 3),
         ("FOLLOWERS", 8 + len(followers) * 18, 29, "#fff", 1)],
        [(">LATEST PUSH", 4, 4, "#fff", 1)]
        + [(line[:18], 4, 15 + i * 9, LILAC, 1) for i, line in enumerate(lines[:2])]
        + [(stats["pushed"], 4, 34, GREY, 1), ("TOP LANGUAGE", 4, 46, "#fff", 1),
           (stats["language"][:9], 4, 56, SKY, 2)]]
    for i, (label, value, color) in enumerate((("REPOS", stats["repos"], SKY),
                                               ("FOLLOWING", stats["following"], LILAC), ("SINCE", stats["since"], ROSE))):
        pages[0] += [(label, 4, 43 + i * 10, GREY, 1), (value, 114 - len(value) * 6, 43 + i * 10, color, 1)]

    body, css = "", ""
    for number, page in enumerate(pages):
        total, done, start = sum(len(line[0]) for line in page), 0, number * FRAMES // 2
        body += f'<g class="p{number}">'
        for i, (text, x, y, color, size) in enumerate(page):
            # each line waits under a slightly larger black cover that shrinks letter by letter
            begin = (start + done / total * TYPING) / FRAMES * 100
            done += len(text)
            end = (start + done / total * TYPING) / FRAMES * 100
            body += (f'<path fill="{color}" d="{pixels(text, 24 + x, 6 + y, size)}"/><rect class="c l{number}{i}" '
                     f'x="{23 + x}" y="{5 + y}" width="{len(text) * 6 * size + 1}" height="{7 * size + 2}"/>')
            css += (f".l{number}{i}{{animation-name:l{number}{i}}}@keyframes l{number}{i}{{0%{{transform:scaleX(1)}}"
                    f"{begin:.2f}%{{transform:scaleX(1);animation-timing-function:steps({max(1, len(text))},end)}}"
                    f"{end:.2f}%,100%{{transform:scaleX(0)}}}}")
        body += "</g>"
    css = (f".c{{transform:scaleX(0);transform-box:fill-box;transform-origin:100% 0;animation:{LOOP}s linear infinite}}"
           f".p0,.p1{{animation:p0 {LOOP}s step-end infinite}}.p1{{opacity:0;animation-name:p1}}"
           "@keyframes p0{0%{opacity:1}50%{opacity:0}}@keyframes p1{0%{opacity:0}50%{opacity:1}}") + css
    return body, css


def draw_toolkit(template, stats):
    body, css = draw_screen(stats)
    page = (ROOT / "scripts" / template).read_text(encoding="utf-8")
    for mark in ("<!--screen-->", "/*screen*/"):
        if page.count(mark) != 1:
            sys.exit(f"scripts/{template} has lost its {mark} mark, nothing was changed")
    return page.replace("<!--screen-->", body).replace("/*screen*/", css)


def plain(text):
    return unicodedata.normalize("NFD", str(text)).encode("ascii", "ignore").decode().upper()


def read_stats():
    user = json.loads(fetch(f"https://api.github.com/users/{USER}"))
    repos, number = [], 1
    while True:
        batch = json.loads(fetch(f"https://api.github.com/users/{USER}/repos?per_page=100&sort=pushed&page={number}"))
        repos += batch
        if len(batch) < 100:
            break
        number += 1
    own = [r for r in repos if not r["fork"] and not r["archived"] and not r["private"] and r["name"] not in HIDDEN]
    if not own:
        sys.exit("GitHub returned no repositories, nothing was changed")
    last = max(own, key=lambda r: r["pushed_at"])
    languages = Counter(r["language"] for r in own if r["language"]).most_common(1)
    stats = {"followers": user["followers"], "following": user["following"], "repos": user["public_repos"],
             "since": user["created_at"][:4], "latest": last["name"],
             "pushed": datetime.fromisoformat(last["pushed_at"].replace("Z", "+00:00")).strftime("%d %b %Y"),
             "language": languages[0][0] if languages else "-"}
    return {key: plain(value) for key, value in stats.items()}


def main():
    cards, stats = read_cards(fetch(PORTFOLIO)), read_stats()
    path = ROOT / "README.md"
    readme = path.read_text(encoding="utf-8")
    pattern = r"(<!-- projects:start -->).*?(<!-- projects:end -->)"
    if len(re.findall(pattern, readme, re.S)) != 1:
        sys.exit("README.md needs exactly one pair of projects markers, nothing was changed")
    readme = re.sub(pattern, lambda m: m[1] + list_links(cards) + m[2], readme, flags=re.S)
    files = {ROOT / "assets/projects.svg": draw_row(cards, 2), ROOT / "assets/projects-mobile.svg": draw_row(cards, 1),
             ROOT / "assets/toolkit.svg": draw_toolkit("toolkit.svg", stats),
             ROOT / "assets/toolkit-mobile.svg": draw_toolkit("toolkit-mobile.svg", stats), path: readme}
    for target, content in files.items():
        target.write_text(content, encoding="utf-8")
    print(f"{len(cards)} projects and the computer are up to date")


if __name__ == "__main__":
    main()
