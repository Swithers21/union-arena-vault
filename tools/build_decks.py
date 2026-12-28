#!/usr/bin/env python3
"""Union Arena Vault's newest tournament decks, from Union Arena Decklists' feed (https://unionarenadecklists.com/feed.xml).

The feed is there to be followed: each entry is a deck's character and color, a link to its list, its date and a line on
where it's from. Only the tournament ones are kept, with where they placed; the lists themselves stay on the site, and
the app links to them. Players' names in the feed are left out.

(Bandai's own top-placing lists are on BANDAI TCG+, whose terms don't allow reading it automatically: the app links to
Bandai's page instead.)

  decks.json    {format, generated, source, decks: [{name, color, place, event, date, url}]}   the newest first; ones seen
                before are kept from the last run, KEEP_DAYS back
  version.json  gets a "decks" fingerprint

Usage: python build_decks.py out_dir cache_dir [feed.xml]   (after build_data.py, into the same folder)
"""
import hashlib
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

FORMAT = 1
FEED = "https://unionarenadecklists.com/feed.xml"
SITE = "https://unionarenadecklists.com/"
UA = "UnionArenaVault/1.0 (personal collection app, reads this feed once a day; github.com/Swithers21/union-arena-vault)"
KEEP_DAYS, KEEP = 60, 400
COLORS = ("Red", "Blue", "Green", "Yellow", "Purple")


def event_of(text):
    """"Tournament list from BCM 12/15, submitted by Someone." -> "BCM 12/15"."""
    t = re.sub(r"<[^>]+>", " ", str(text or ""))
    m = re.search(r"\b(?:from|at)\s+(.+)", re.sub(r"\s+", " ", t).strip())
    if not m:
        return ""
    e = re.split(r"\s*(?:[,;.]\s*|\s)(?:submitted|piloted|played|posted|shared)\s+by\b|\s+by\s+\S+[.!]?$|\.\s|\s+[—–-]\s+", m.group(1), maxsplit=1)[0]
    return e.strip(" .,;:")[:90]


def read_feed(xml):
    out = []
    # (no entities or doctype in a feed worth reading: refused, so nothing in it can grow or reach outside it)
    if b"<!DOCTYPE" in xml[:2000].upper() or b"<!ENTITY" in xml.upper():
        raise ValueError("the feed has a doctype")
    for item in ET.fromstring(xml).iter("item"):
        get = lambda k: (item.findtext(k) or "").strip()
        url, title = get("link") or get("guid"), get("title")
        m = re.search(r"/tournament-(?:(\d{1,3})(?:st|nd|rd|th))?", url)
        if not url.startswith(SITE) or not m or not title:
            continue
        c = re.search(r"\s*\(([A-Za-z]+)\)\s*$", title)
        color = c.group(1).capitalize() if c and c.group(1).capitalize() in COLORS else ""
        try:
            day = parsedate_to_datetime(get("pubDate")).date().isoformat()
        except (TypeError, ValueError):
            day = ""
        out.append({"name": title[:c.start()].strip() if color else title, "color": color, "place": int(m.group(1)) if m.group(1) else 0,
                    "event": event_of(get("description")), "date": day, "url": url})
    return out


def merge(new, old, today):
    first = (today - timedelta(days=KEEP_DAYS)).isoformat()
    by = {d["url"]: d for d in old if isinstance(d, dict) and str(d.get("url", "")).startswith(SITE)}
    by.update({d["url"]: d for d in new})
    keep = [d for d in by.values() if d["date"] >= first or not d["date"]]
    return sorted(keep, key=lambda d: (d["date"], -(d["place"] or 999), d["name"]), reverse=True)[:KEEP]


def write(out_dir, decks, generated):
    text = json.dumps({"format": FORMAT, "generated": generated, "source": SITE, "decks": decks}, ensure_ascii=False, separators=(",", ":"))
    path = os.path.join(out_dir, "decks.json")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".tmp", path)
    vpath = os.path.join(out_dir, "version.json")
    with open(vpath, encoding="utf-8") as f:
        v = json.load(f)
    v["decks"] = hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
    with open(vpath, "w", encoding="utf-8") as f:
        json.dump(v, f, separators=(",", ":"))


def main(argv):
    if len(argv) not in (3, 4):
        print(__doc__)
        return 2
    kept = os.path.join(argv[2], "decks-kept.json")
    os.makedirs(argv[2], exist_ok=True)
    try:
        with open(kept, encoding="utf-8") as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = []
    new = []
    try:
        if len(argv) == 4:
            with open(argv[3], "rb") as f:
                xml = f.read()
        else:
            with urllib.request.urlopen(urllib.request.Request(FEED, headers={"User-Agent": UA}), timeout=60) as r:
                xml = r.read(8_000_000)
        new = read_feed(xml)
    except Exception as e:  # (the site's away: yesterday's stay)
        print("Couldn't read the feed (%s); keeping the ones from before" % e)
    decks = merge(new, old, date.today())
    with open(kept, "w", encoding="utf-8") as f:
        json.dump(decks, f, ensure_ascii=False, separators=(",", ":"))
    if decks:
        write(argv[1], decks, datetime.now(timezone.utc).isoformat(timespec="seconds"))
    print("Tournament decks: %d in the feed today, %d kept" % (len(new), len(decks)))
    if new:
        print("  the newest: %s" % json.dumps(new[0], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
