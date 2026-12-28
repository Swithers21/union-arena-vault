#!/usr/bin/env python3
"""Union Arena Vault's newest tournament decks, from Union Arena Decklists (https://unionarenadecklists.com).

Once a night, its feed and the "Hosted event results" on its front page (the feed has only the newest 50 lists of every
kind, most days none of them from a tournament): each one's character and color, where it placed, the event and date, and
a link to its list. The lists themselves stay on the site, and the app links to them. Players' names are left out. The
site's robots.txt is read first and followed.

(Bandai's own top-placing lists are on BANDAI TCG+, whose terms don't allow reading it automatically: the app links to
Bandai's page instead.)

  decks.json    {format, generated, source, decks: [{name, color, place, event, date, url}]}   the newest first; ones seen
                before are kept from the last run, KEEP_DAYS back
  version.json  gets a "decks" fingerprint

Usage: python build_decks.py out_dir cache_dir [feed.xml [front.html]]   (after build_data.py, into the same folder)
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
from html.parser import HTMLParser
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

FORMAT = 1
FEED = "https://unionarenadecklists.com/feed.xml"
SITE = "https://unionarenadecklists.com/"
UA = "UnionArenaVault/1.0 (personal collection app, looks once a day; github.com/Swithers21/union-arena-vault)"
KEEP_DAYS, KEEP = 60, 400
COLORS = ("Red", "Blue", "Green", "Yellow", "Purple")
# (a tournament's list: .../kenpachi-zaraki-green/tournament-1st-bleach-9.html, or event-1st-...)
PLACED = re.compile(r"/(?:tournament|event)-(?:(\d{1,3})(?:st|nd|rd|th))?")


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
        m = PLACED.search(url)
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


class Links(HTMLParser):
    """The page's links and the words in each: [(href, text)]."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.href, self.words = [], None, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href, self.words = dict(attrs).get("href") or "", []

    def handle_data(self, data):
        if self.href is not None:
            self.words.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.href is not None:
            self.links.append((self.href, re.sub(r"\s+", " ", " ".join(self.words)).strip()))
            self.href = None


def read_front(html):
    """The front page's event results: links that say "tournament list Mirko (Red) tournament list · Bear Cave CCG Local · Somebody ·
    2026-12-26" (the one before the date is the player's name: left out)."""
    p = Links()
    p.feed(html)
    out = []
    for href, text in p.links:
        url = urljoin(SITE, href)
        m = PLACED.search(url)
        t = re.match(r"(?:(?:tournament|event) list\s+)?(.+?)\s*\((%s)\)\s*(?:tournament|event) list\s*·\s*(.+?)\s*·\s*(\d{4}-\d\d-\d\d)\b" % "|".join(COLORS), text)
        if not url.startswith(SITE) or not m or not t:
            continue
        parts = [x.strip() for x in t.group(3).split("·")]
        out.append({"name": t.group(1).strip()[:90], "color": t.group(2), "place": int(m.group(1)) if m.group(1) else 0,
                    "event": " ".join(parts[:-1] if len(parts) > 1 else parts)[:90], "date": t.group(4), "url": url})
    return out


def once(decks):
    """The site can have a deck twice (as a tournament's and as an event's): the first of them."""
    seen, out = set(), []
    for d in decks:
        k = (d["name"], d["color"], d["place"], d["event"], d["date"])
        if d["event"] and d["place"] and k in seen:
            continue
        seen.add(k)
        out.append(d)
    return out


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
        return r.read(8_000_000)


def allowed():
    """What the site's robots.txt lets this read: a check for an address. (No such file: anything; no answer: nothing.)"""
    rules = RobotFileParser()
    try:
        rules.parse(fetch(SITE + "robots.txt").decode("utf-8", "replace").splitlines())
    except HTTPError as e:
        if e.code not in (404, 410):
            raise
        rules.parse([])
    return lambda url: rules.can_fetch("UnionArenaVault", url)


def merge(new, old, today):
    first = (today - timedelta(days=KEEP_DAYS)).isoformat()
    by = {d["url"]: dict(d, name=re.sub(r"^(?:tournament|event) list ", "", str(d["name"]))) for d in old if isinstance(d, dict) and str(d.get("url", "")).startswith(SITE)}
    by.update({d["url"]: d for d in new})
    keep = [d for d in by.values() if d["date"] >= first or not d["date"]]
    return once(sorted(keep, key=lambda d: (d["date"], -(d["place"] or 999), d["name"], d["url"]), reverse=True))[:KEEP]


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
    if len(argv) not in (3, 4, 5):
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
        may = (lambda url: True) if len(argv) > 3 else allowed()
        for n, (url, reader) in enumerate(((FEED, read_feed), (SITE, lambda b: read_front(b.decode("utf-8", "replace"))))):
            if len(argv) > 3 and len(argv) <= 3 + n:
                continue
            if not may(url):
                print("The site asks not to be read automatically: %s" % url)
                continue
            try:
                if len(argv) > 3:
                    with open(argv[3 + n], "rb") as f:
                        got = reader(f.read())
                else:
                    got = reader(fetch(url))
                print("%s: %d tournament decks" % (url, len(got)))
                new += got
            except Exception as e:  # (one of them's away: the other, and the ones from before)
                print("Couldn't read %s (%s)" % (url, e))
    except Exception as e:  # (the site's away: the ones from before stay)
        print("Couldn't reach the site (%s); keeping the ones from before" % e)
    decks = merge(new, old, date.today())
    with open(kept, "w", encoding="utf-8") as f:
        json.dump(decks, f, ensure_ascii=False, separators=(",", ":"))
    if decks:
        write(argv[1], decks, datetime.now(timezone.utc).isoformat(timespec="seconds"))
    print("Tournament decks: %d today, %d kept" % (len(new), len(decks)))
    if new:
        print("  the newest: %s" % json.dumps(new[0], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
