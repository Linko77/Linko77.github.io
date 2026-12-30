"""Check the JSON files in data/ that index.html loads.

Run from anywhere: python3 .github/scripts/check_data.py
"""
import json
import re
import sys
from html import unescape
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

# Text fields each entry needs; index.html would print "undefined" without them.
ENTRY_FIELDS = {
    "news": ["month", "year", "emoji", "tag", "html"],
    "papers": ["title", "authors", "venue", "month", "year"],
    "projects": ["title", "month", "year", "tech", "description"],
}
PROFILE_FIELDS = ["name", "role", "university", "description"]

errors = []


def error(name, message):
    errors.append(f"data/{name}.json: {message}")


def load(name):
    try:
        return json.loads((ROOT / "data" / f"{name}.json").read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        error(name, "file is missing")
    except json.JSONDecodeError as e:
        error(name, f"line {e.lineno}, column {e.colno}: not valid JSON ({e.msg})")
    except UnicodeDecodeError:
        error(name, "file is not saved as UTF-8")
    return None


def check_text(name, where, item, fields):
    for field in fields:
        if not isinstance(item.get(field), str) or not item[field].strip():
            error(name, f'{where}: "{field}" is missing or is not text')


def check_local_file(name, where, path):
    """Links to other sites, page anchors and mailto: are not checked."""
    if re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:|//|#", path):
        return
    path = unquote(re.split(r"[?#]", path)[0]).lstrip("/")
    if path and not (ROOT / path).exists():
        error(name, f"{where}: file not found: {path}")


def check_links(name, where, links):
    if not isinstance(links, list):
        error(name, f'{where}: "links" is missing or is not a list')
        return
    for i, link in enumerate(links, 1):
        spot = f"{where}, link {i}"
        if not isinstance(link, dict):
            error(name, f"{spot}: is not an object")
            continue
        check_text(name, spot, link, ["label", "href"])
        if isinstance(link.get("href"), str):
            check_local_file(name, spot, link["href"])


def check_entries(name):
    entries = load(name)
    if entries is None:
        return
    if not isinstance(entries, list):
        error(name, "must be a list: [ ... ]")
        return
    for i, entry in enumerate(entries, 1):
        where = f"entry {i}"
        if not isinstance(entry, dict):
            error(name, f"{where}: is not an object")
            continue
        check_text(name, where, entry, ENTRY_FIELDS[name])
        if isinstance(entry.get("month"), str) and entry["month"] not in MONTHS:
            error(name, f'{where}: month "{entry["month"]}" must be one of {", ".join(MONTHS)}')
        if isinstance(entry.get("year"), str) and not re.fullmatch(r"[0-9]{4}", entry["year"]):
            error(name, f'{where}: year "{entry["year"]}" must be four digits')
        if name != "news":
            check_links(name, where, entry.get("links"))
        if isinstance(entry.get("image"), str):
            check_local_file(name, where, entry["image"])


def check_profile():
    profile = load("profile")
    if profile is None:
        return
    if not isinstance(profile, dict):
        error("profile", "must be an object: { ... }")
        return
    check_text("profile", "profile", profile, PROFILE_FIELDS)
    bio = profile.get("bio")
    if not isinstance(bio, list) or not all(isinstance(p, str) for p in bio):
        error("profile", '"bio" must be a list of text')
    check_links("profile", "profile", profile.get("links"))
    if isinstance(profile.get("photo"), str):
        check_local_file("profile", "photo", profile["photo"])

    # Link previews and search engines read these from index.html, so they are written there a second time.
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    for tag, field in [("og:title", "name"), ("og:description", "description")]:
        match = re.search(rf'<meta property="{tag}" content="([^"]*)">', html)
        if not match or unescape(match[1]) != profile.get(field):
            error("profile", f'"{field}" does not match {tag} in index.html; update both')
    match = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    try:
        person = json.loads(match[1])["mainEntity"]
        if person["name"] != profile.get("name"):
            error("profile", '"name" does not match the ld+json block in index.html; update both')
    except (TypeError, KeyError, json.JSONDecodeError):
        errors.append("index.html: the ld+json block is missing or broken")


check_profile()
for section in ENTRY_FIELDS:
    check_entries(section)

if errors:
    print("\n".join(errors))
    sys.exit(1)
print("All data files are OK.")
