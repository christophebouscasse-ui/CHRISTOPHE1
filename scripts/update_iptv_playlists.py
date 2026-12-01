#!/usr/bin/env python3
"""Regénère les playlists IPTV "perso" depuis iptv-org (https://github.com/iptv-org/iptv).

Genere a la racine du depot :
  - iptv-monde-perso.m3u            : monde entier (index.m3u)
  - iptv-perso-ca-be-ch-cn-fr.m3u   : CA + BE + CH + CN + FR
  - iptv-theme-news.m3u             : categorie news (monde)
  - iptv-theme-sport.m3u            : categorie sports (monde)
  - iptv-theme-films.m3u            : categorie movies (monde)
  - iptv-theme-series.m3u           : categorie series (monde)

Stdlib uniquement (urllib). Dedupe par URL, filtre le contenu adulte (group-title XXX).
Usage : python scripts/update_iptv_playlists.py
"""
import datetime
import os
import re
import urllib.request

BASE = "https://iptv-org.github.io/iptv/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

PAYS_PERSO = ["ca", "be", "ch", "cn", "fr"]
THEMES = [("news", "news"), ("sport", "sports"), ("films", "movies"), ("series", "series")]


def fetch(url: str, timeout: int = 120) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def parse_blocks(m3u: str):
    blocks, pending = [], None
    for line in m3u.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#EXTINF"):
            pending = s
        elif s.startswith("#"):
            continue
        elif pending is not None:
            blocks.append((pending, s))
            pending = None
    return blocks


def is_xxx(extinf: str) -> bool:
    return bool(re.search(r'group-title="[^"]*xxx', extinf, re.I))


def count(blocks) -> int:
    seen = set()
    for extinf, url in blocks:
        if not is_xxx(extinf):
            seen.add(url)
    return len(seen)


def build(blocks, header_lines) -> str:
    seen, out = set(), ["#EXTM3U"] + header_lines
    for extinf, url in blocks:
        if is_xxx(extinf) or url in seen:
            continue
        seen.add(url)
        out.append(extinf)
        out.append(url)
    return "\n".join(out) + "\n"


def main() -> None:
    files = {}

    blocks = parse_blocks(fetch(BASE + "index.m3u"))
    n = count(blocks)
    content = build(blocks, [
        f'# Playlist PERSO "MONDE" - regeneree le {TODAY} depuis iptv-org (github.com/iptv-org/iptv)',
        f"# {n} chaines uniques (dedupe par URL, contenu adulte filtre)",
        "# A charger dans TiviMate / IPTV Smarters / OTT Navigator / VLC (Ouvrir un flux reseau)",
        "# Astuce: pour les chaines [Geo-blocked], activer un VPN sur le pays concerne",
    ])
    files["iptv-monde-perso.m3u"] = (content, n)

    allb, per = [], {}
    for c in PAYS_PERSO:
        b = parse_blocks(fetch(BASE + f"countries/{c}.m3u"))
        per[c] = len(b)
        allb.extend(b)
    n = count(allb)
    content = build(allb, [
        f"# Playlist PERSO CA+BE+CH+CN+FR - regeneree le {TODAY} depuis iptv-org",
        "# Par pays: " + ", ".join(f"{c.upper()}={per[c]}" for c in PAYS_PERSO) + f" -> {n} chaines uniques",
        "# Version LEGERE (chargement rapide sur Fire Stick) - monde entier: iptv-monde-perso.m3u",
    ])
    files["iptv-perso-ca-be-ch-cn-fr.m3u"] = (content, n)

    for theme, cat in THEMES:
        b = parse_blocks(fetch(BASE + f"categories/{cat}.m3u"))
        n = count(b)
        content = build(b, [
            f"# Playlist THEME {theme.upper()} (monde entier) - regeneree le {TODAY} depuis iptv-org (categorie {cat})",
            f"# {n} chaines uniques",
        ])
        files[f"iptv-theme-{theme}.m3u"] = (content, n)

    for name, (content, n) in files.items():
        path = os.path.join(ROOT, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"OK {name}: {n} chaines, {len(content)/1e3:.0f} Ko")


if __name__ == "__main__":
    main()
