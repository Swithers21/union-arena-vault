#!/usr/bin/env python3
"""Union Arena Vault's card data, from tcgplayer-data.json (update_tcgcsv.py).

  catalog.json  every Union Arena printing TCGplayer sells: its set, name, card number, rarity, color, card type, and
                whether it's a sealed product, an Action Point card, or has no photo yet. Changes only when TCGplayer
                adds or changes products.
  prices.json   today's prices, by printing and finish (Normal, Foil): market, lowest listing, and the market price 1, 7
                and 30 days ago. Changes every day.
  version.json  when both were made (a small file the app checks to know whether to fetch the others).

A card's number says which card it is: "UE01BT/BLC-1-085" is the product it came in (UE01BT), then the card: its title
(BLC, Bleach), volume and place. Its parallels (SR★, SR★★...) and its promos ("UEPR/BLC-1-085") are the same card, and
have the same number after the slash. Rarities are written with the stars on the card: TCGplayer's "SR**" is "SR★★".

catalog.json also has each set's title (the anime or game: "BLC"), the titles' names, and which of TCGplayer's sets
belong with a set ("extras"): its Release Event cards and its starter deck. A master set can take them in.

Both are laid out by column (one list per field, in the same order) so the app reads them quickly, in the background.

Usage: python build_data.py path/to/tcgplayer-data.json out_dir
"""
import hashlib
import json
import os
import re
import sys
from collections import Counter

FORMAT = 1
TYPES = ["", "Character", "Event", "Site", "Action Point"]
COLORS = ["", "Red", "Blue", "Green", "Yellow", "Purple"]


def read_data(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------- card numbers ----------
def card_number(number):
    """The number as it's printed: "UE01BT/BLC-1-085". The star TCGplayer puts on some parallels' ("...AP01*") goes (the
    rarity says it), and a slash it left out after a promo's "UEPR" comes back."""
    n = re.sub(r"\s+", "", str(number or "")).upper().replace("_", "/")
    n = re.sub(r"[*★]+$", "", n)
    n = re.sub(r"^(UEPR|U[A-Z]{0,2}\d{2}[A-Z]{2})[-]?(?=[A-Z0-9]{3}-)(?!/)", r"\1/", n)
    return n


CARD = re.compile(r"^([A-Z0-9]{2,4})-(?:([0-9A-Z])-)?(AP)?(\d{1,3})$")


def card_key(number):
    """Which card a number is, whatever it came in: "UEPR/BLC-1-085" -> ("BLC", "1", "", 85); None if it isn't one."""
    m = CARD.match(card_number(number).split("/")[-1])
    return (m.group(1), m.group(2) or "", m.group(3) or "", int(m.group(4))) if m else None


def stars(rarity):
    return re.sub(r"\*", "★", str(rarity or "").strip())


# ---------- sets ----------
CODE = re.compile(r"^\s*(U[A-Z]{0,2}\d{2}[A-Z]{2}|UEPR)\s*:\s*", re.I)


def set_name(name):
    """"UE22BT: CHAINSAW MAN" -> "CHAINSAW MAN" (its code has a place of its own)."""
    return CODE.sub("", str(name or "")).strip() or str(name or "").strip()


def set_code(code, name):
    c = re.sub(r"[^A-Z0-9_]", "", str(code or "").upper()) or (CODE.match(str(name or "")) or [None, ""])[1].upper()
    return c.replace("_", " ")


# what a set's name has besides its title's: "Bleach Vol.2", "... Starter Deck", "... Release Event Cards"
BESIDES = re.compile(r"\s*(\bVol\.?\s*\d+|\b(?:Super )?Pre-?Release\b|\bStarter Deck\b|\bAdvanced Deck\b|\bRelease Event( Cards?)?\b|\bSpecial Booster\b"
                     r"|\bPrecious Booster\b|\bBooster( Pack)?\b)\s*", re.I)


def title_name(name):
    n = re.sub(r"^New Card Selection:\s*", "", set_name(name), flags=re.I)
    return re.sub(r"\s{2,}", " ", BESIDES.sub(" ", n)).strip(" :")


def titles_of(groups, numbers):
    """(each set's title code, {code: the title's name}). A set's title is the one most of its cards have (a set of many
    titles, like the promos, has none); a title's name is its first booster set's, without "Vol.2" and the like."""
    of = []
    for i in range(len(groups)):
        n = Counter(k[0] for k in numbers[i] if k)
        top = n.most_common(1)
        of.append(top[0][0] if top and top[0][1] >= .6 * sum(n.values()) else "")
    names = {}
    order = sorted(range(len(groups)), key=lambda i: (0 if re.search(r"BT$", set_code(groups[i][2], groups[i][1])) else 1, groups[i][3] or "9"))
    for i in order:
        if of[i] and of[i] not in names:
            names[of[i]] = title_name(groups[i][1])
    return of, names


STEM = re.compile(r"^(U[A-Z]{0,2}\d{2})(BT|ST|DC|NC)(?: (RE|PRE))?$")


def links(groups, titles):
    """{a set's TCGplayer group id: [the group ids of what goes with it]}: a booster set's Release Event cards and its
    starter deck (UE24BT: UE24BT RE, UE24ST), a starter deck's pre-release (UE01ST: UE01ST PRE); only of the same title
    (UE10DC is a Bleach deck, UE10BT is Attack on Titan)."""
    at = [STEM.match(set_code(g[2], g[1])) for g in groups]
    out = {}
    for i, m in enumerate(at):
        if not m or m.group(3):
            continue
        for j, x in enumerate(at):
            if i == j or not x or x.group(1) != m.group(1) or titles[i] != titles[j]:
                continue
            own = x.group(2) == m.group(2) and x.group(3)
            if own or (m.group(2) == "BT" and x.group(2) != "BT"):
                out.setdefault(str(groups[i][0]), []).append([0 if x.group(3) == "RE" else 1, groups[j][0]])
    return {k: [g for _, g in sorted(v)] for k, v in out.items()}


# ---------- the catalog ----------
def build(data):
    rarities, subtypes, details = [stars(r) for r in data["rarities"]], data["subtypes"], data.get("details") or {}
    groups, products = data["groups"], data["products"]
    numbers = [[] for _ in groups]
    colors, typed = {}, {}
    for row in products:
        k = card_key(row[3]) if not (len(row) > 6 and row[6] == 1) else None
        numbers[row[1]].append(k)
        t, c = (details.get(str(row[0])) or ["", ""])[:2]
        # (a printing TCGplayer hasn't given a color or a type yet: its other printings' say)
        if k and c in COLORS and c:
            colors.setdefault(k, c)
        if k and t in TYPES and t:
            typed.setdefault(k, t)
    titles, title_names = titles_of(groups, numbers)
    # sets, in the order they came out (newest first); unknown dates last. The promos are added to all the time, so
    # they've no date of their own: last. (On the same day, the set itself before its Release Event cards)
    dates = ["" if set_code(g[2], g[1]) == "UEPR" else g[3] or "" for g in groups]
    order = sorted(range(len(groups)), key=lambda i: (dates[i] or "0000", " " not in set_code(groups[i][2], groups[i][1]), set_code(groups[i][2], groups[i][1]).endswith("BT")), reverse=True)
    set_at = {g: n for n, g in enumerate(order)}
    names, name_at = [], {}
    cols = {k: [] for k in ("id", "set", "name", "num", "rar", "kind", "type", "color")}
    price = {"id": [], "p": []}
    counts = [[0, 0] for _ in groups]
    for row in products:
        pid, gi, name, number, ri, prices = row[0], row[1], row[2], row[3], row[4], row[5]
        sealed = len(row) > 6 and row[6] == 1
        no_photo = len(row) > 7 and row[7] == 1
        key = None if sealed else card_key(number)
        t, c = (details.get(str(pid)) or ["", ""])[:2]
        t, c = t if t in TYPES and t else typed.get(key, ""), c if c in COLORS and c else colors.get(key, "")
        ap = not sealed and (t == "Action Point" or bool(key and key[2]) or str(rarities[ri] or "").startswith("AP"))
        # kind: 0 a card, 1 sealed, 2 an Action Point card, +4 no photo yet
        kind = (1 if sealed else 2 if ap else 0) + (4 if no_photo else 0)
        if name not in name_at:
            name_at[name] = len(names)
            names.append(name)
        cols["id"].append(pid)
        cols["set"].append(set_at[gi])
        cols["name"].append(name_at[name])
        cols["num"].append("" if sealed else card_number(number))
        cols["rar"].append(ri)
        cols["kind"].append(kind)
        cols["type"].append(0 if sealed else 4 if ap else TYPES.index(t))
        cols["color"].append(0 if sealed or ap else COLORS.index(c))
        counts[gi][1 if sealed else 0] += 1
        if prices:
            price["id"].append(pid)
            price["p"].append(prices)
    sets = [[groups[i][0], set_name(groups[i][1]), set_code(groups[i][2], groups[i][1]), dates[i], counts[i][0], counts[i][1], titles[i]] for i in order]
    catalog = {"format": FORMAT, "sets": sets, "titles": dict(sorted(title_names.items())), "rarities": rarities, "types": TYPES, "colors": COLORS,
               "names": names, "cards": cols, "extras": links(groups, titles)}
    prices = {"format": FORMAT, "generated": data.get("generated"), "history": data.get("history") or {},
              "editions": subtypes, "prices": price}
    return catalog, prices


def write(out_dir, catalog, prices):
    os.makedirs(out_dir, exist_ok=True)
    stamps = {}
    for name, obj in (("catalog", catalog), ("prices", prices)):
        text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        path = os.path.join(out_dir, name + ".json")
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(path + ".tmp", path)
        stamps[name] = hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
    version = {"format": FORMAT, "generated": prices.get("generated"), "catalog": stamps["catalog"], "prices": stamps["prices"]}
    vpath = os.path.join(out_dir, "version.json")
    # (what the other builder added, the latest decks, stays)
    try:
        with open(vpath, encoding="utf-8") as f:
            old = json.load(f)
        if "decks" in old and os.path.exists(os.path.join(out_dir, "decks.json")):
            version["decks"] = old["decks"]
    except (OSError, ValueError):
        pass
    with open(vpath, "w", encoding="utf-8") as f:
        json.dump(version, f, separators=(",", ":"))
    return version


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    catalog, prices = build(read_data(argv[1]))
    v = write(argv[2], catalog, prices)
    n = len(catalog["cards"]["id"])
    print("Union Arena Vault data: %d printings in %d sets of %d titles, %d priced, %d sets with others linked (%s)"
          % (n, len(catalog["sets"]), len(catalog["titles"]), len(prices["prices"]["id"]), len(catalog["extras"]), v))
    # (what a new kind of number or set name would show up as)
    odd = [x for x, k in zip(catalog["cards"]["num"], catalog["cards"]["kind"]) if (k & 3) != 1 and not card_key(x)]
    if odd:
        print("  %d numbers not in the usual form: %s" % (len(odd), ", ".join(odd[:12])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
