#!/usr/bin/env python3
"""build_museum_site.py: writes the publish folder of The Museum's own host, museum.stavtheodor.com (2026-11-28).

The museum moved off stavtheodor.com/museum/ to its own subdomain, served by GitHub Pages from the public repo
Ronkimhi/theodora-museum. Its sources stay here in museum/ (data, js, css, the hand-made timeline and gallery
pages, and museum/artists/, which build_artist_pages.py writes first). This script copies the public part of
museum/ into _museum/ (gitignored, rebuilt from scratch every run) and moves it to the root of the new host:

  /museum/<x> on stavtheodor.com   becomes   /<x> on museum.stavtheodor.com

  - https://stavtheodor.com/museum/... (canonical, og:url, JSON-LD) becomes https://museum.stavtheodor.com/...
  - a root relative /museum/... path (href, src, import map, CSS url(), JS strings) loses its /museum prefix
  - a root relative link that leaves the museum (/, /about/, /#radar, /privacy/) becomes an absolute link to
    https://stavtheodor.com, except the three icons, which are copied in (and the two site fonts the artist
    pages' bridge names in CSS, copied into fonts/)
  - the gallery's "came from the museum" test compares the referrer with this host instead of a /museum/ path
  - the site wide JSON-LD nodes (#org, #stav, #site) and the og-image fallback stay on stavtheodor.com

It adds CNAME, .nojekyll, robots.txt and a short README; tools/build_sitemap.py writes _museum/sitemap.xml after
it, and the museum gate in tools/check_site.py checks the result. The old /museum/ files stay in the repo and on
stavtheodor.com until the Cloudflare 301s replace them. .github/workflows/pages.yml pushes _museum/ to
Ronkimhi/theodora-museum after every deploy of main. python3 build.py runs this script. By hand:

    python3 museum/tools/build_museum_site.py
"""

import os
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
MUSEUM = HERE.parent
ROOT = MUSEUM.parent
OUT = ROOT / "_museum"

MAIN = "https://stavtheodor.com"
HOST = "museum.stavtheodor.com"
NEW = f"https://{HOST}"

# Served from museum/, copied whole; museum/tools/ (the build) never leaves the repo.
PUBLIC = ("index.html", "artists", "gallery", "css", "js", "fonts", "vendor", "data")
# Moved to the new host (text the museum wrote itself); vendor/ and data/ are copied byte for byte.
REHOST_EXT = {".html", ".js", ".css"}
REHOST_SKIP = ("vendor/",)
# The icons every museum page names at the root of its host.
ICONS = ("favicon.svg", "favicon-32.png", "apple-touch-icon.png")
# The two site fonts the museum bridge on every artist page uses (2026-12-05), served from /fonts/ like the main
# site's, so the museum host makes no cross-origin font request.
FONTS = ("fonts/plus-jakarta-sans-latin.woff2", "fonts/dm-serif-display-latin.woff2")

ROOT_LINK = re.compile(r'(\b(?:href|src)=")(/(?!/|museum/)[^"]*)"')
MUSEUM_PATH = re.compile(r'(?<=["\'`(])/museum/')
REFERRER = "document.referrer.includes('/museum/')"

ROBOTS = f"""# The Museum at THEODORA, {HOST}
# All crawlers, including AI/LLM crawlers, are welcome to read and index this site.

User-agent: *
Allow: /

# AI / LLM crawlers: explicitly allowed
""" + "".join(f"User-agent: {ua}\nAllow: /\n" for ua in (
    "GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User", "Claude-SearchBot", "Claude-Web",
    "anthropic-ai", "PerplexityBot", "Perplexity-User", "Google-Extended", "Googlebot", "Applebot",
    "Applebot-Extended", "Bingbot", "CCBot", "Amazonbot", "Meta-ExternalAgent", "Bytespider", "cohere-ai")) + f"""
Sitemap: {NEW}/sitemap.xml
"""

README = f"""# The Museum at THEODORA

The built pages of {NEW}/, an interactive map of art history with walkable 3D galleries, made by
THEODORA Art Advisory ({MAIN}/). Text from Wikipedia (CC BY-SA 4.0), images from Wikimedia Commons.

This repository is published automatically from the museum folder of Ronkimhi/stavtheodor. Do not edit it
here: every publish replaces its files.
"""


def rehost(text):
    text = text.replace(f"{MAIN}/museum/", f"{NEW}/")
    text = text.replace(REFERRER, "document.referrer.startsWith(location.origin + '/')")
    text = ROOT_LINK.sub(lambda m: m.group(1) + (m.group(2) if m.group(2).lstrip("/") in ICONS
                                                 else MAIN + m.group(2)) + '"', text)
    return MUSEUM_PATH.sub("/", text)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    count = 0
    for name in PUBLIC:
        src = MUSEUM / name
        paths = [src] if src.is_file() else sorted(p for p in src.rglob("*") if p.is_file())
        for p in paths:
            rel = p.relative_to(MUSEUM).as_posix()
            if p.name.startswith(".") or "__pycache__" in rel:
                continue
            dest = OUT / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if p.suffix in REHOST_EXT and not rel.startswith(REHOST_SKIP):
                dest.write_text(rehost(p.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
            else:
                shutil.copyfile(p, dest)
            count += 1
    for icon in ICONS + FONTS:
        shutil.copyfile(ROOT / icon, OUT / icon)
    (OUT / "CNAME").write_text(HOST + "\n", encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    (OUT / "robots.txt").write_text(ROBOTS, encoding="utf-8", newline="\n")
    (OUT / "README.md").write_text(README, encoding="utf-8", newline="\n")
    print(f"_museum/: {count} museum files for {NEW}/, plus icons, CNAME, robots.txt (sitemap.xml next)")


if __name__ == "__main__":
    os.chdir(ROOT)
    main()
