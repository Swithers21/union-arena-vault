// Union Arena Vault's card data, in the background: every Union Arena printing TCGplayer sells and today's prices (made
// each night by tools/build_data.py). Reading and searching it happens here, so the screen never waits.
// Asked by data.js: {id, type, args} -> {id, result} or {id, error}.
import {parseList} from "./decklist.js";
import {cardKey, productOf, bareNumber, titleOf, numberOf, starsOf, cleanName, versionOf} from "./numbers.js";

let C = null;            // the catalog (columns), once loaded
let P = new Map();       // product id -> its prices
let EDS = [], HISTORY = {}, GENERATED = null;
let byId = new Map();    // product id -> row
let bySet = [];          // set -> rows, in card-number order
let byCard = new Map();  // a card's key ("blc-1-85") -> its rows, every printing
let groupOf = [];        // row -> its group: the same card (by its number), or a sealed product
let groups = [];         // group -> {key, rows, name (lowercased, letters and digits), text (name, title, color: what a search looks in)}
let versions = [];       // row -> what else its name says, for a search ("winner", "serial numbered")
let nameAt = new Map();  // a lowercased name -> its groups
let mainOf = [];         // set -> the title and volume most of its cards have ("BLC-1-"): left off in the set's own list
let extrasOf = new Map();// a set -> the sets that go with it (its Release Event cards, its starter deck)
let VERSION = null;

const base = new URL("../data/", self.location.href);
// a name or a title, for searching: lowercase letters and digits, a space for anything else
const plain = s => String(s || "").toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f’'.]/g, "").replace(/[^a-z0-9]+/g, " ").trim();

async function getJSON(name, v) {
  const r = await fetch(new URL(name + (v ? "?v=" + v : ""), base), {cache: v ? "force-cache" : "no-store"});
  if (!r.ok) throw new Error(name + ": " + r.status);
  return r.json();
}

async function load({known}) {
  let v = null;
  try { v = await getJSON("version.json"); } catch (e) { v = known || null; }   // (offline: the last copy kept)
  if (!v) throw new Error("No card data yet");
  const [cat, pr] = await Promise.all([getJSON("catalog.json", v.catalog), getJSON("prices.json", v.prices)]);
  C = cat; SETS = null; MARKET = null; VERSION = v; EDS = pr.editions.slice(); HISTORY = pr.history || {}; GENERATED = pr.generated;
  P = new Map();
  pr.prices.id.forEach((id, i) => P.set(id, pr.prices.p[i]));
  const c = C.cards, n = c.id.length;
  byId = new Map(); bySet = C.sets.map(() => []); byCard = new Map(); groups = []; groupOf = new Array(n); nameAt = new Map();
  versions = C.cards.name.map(i => { const v = versionOf(C.names[i]); return v ? " " + plain(v) + " " : ""; });
  const at = new Map();
  for (let r = 0; r < n; r++) {
    byId.set(c.id[r], r);
    bySet[c.set[r]].push(r);
    const sealed = (c.kind[r] & 3) === 1, key = sealed ? "" : cardKey(c.num[r]), k = key || "p" + c.id[r];
    if (!at.has(k)) { at.set(k, groups.length); groups.push({key, rows: []}); }
    const g = at.get(k);
    groupOf[r] = g; groups[g].rows.push(r);
    if (key && !byCard.has(key)) byCard.set(key, groups[g].rows);
  }
  for (const g of groups) {
    // (the card's name: the commonest of its printings', in case one's spelled differently)
    const count = new Map();
    for (const r of g.rows) { const nm = cleanName(C.names[c.name[r]]); count.set(nm, (count.get(nm) || 0) + 1); }
    g.title = [...count].sort((a, b) => b[1] - a[1])[0][0];
    g.name = plain(g.title);
    const r0 = g.rows[0], t = C.titles[titleOf(c.num[r0])] || "";
    g.text = " " + [g.name, plain(t), titleOf(c.num[r0]).toLowerCase(), plain(C.colors[c.color[r0]]), plain(C.types[c.type[r0]]), (c.kind[r0] & 3) === 1 ? plain(C.sets[c.set[r0]][2]) : ""].join(" ") + " ";
    // (a card's printings: newest set first, the plain one before its parallels)
    g.rows.sort((a, b) => c.set[a] - c.set[b] || starsOf(C.rarities[c.rar[a]]) - starsOf(C.rarities[c.rar[b]]));
    const l = nameAt.get(g.name); if (l) l.push(g); else nameAt.set(g.name, [g]);
  }
  bySet.forEach((rows, i) => {
    rows.sort(binderOrder);
    const count = new Map();
    for (const r of rows) { const m = /^(.*-)(?:AP)?\d+$/.exec(bareNumber(c.num[r])); if (m) count.set(m[1], (count.get(m[1]) || 0) + 1); }
    mainOf[i] = ([...count].sort((a, b) => b[1] - a[1])[0] || [""])[0];
  });
  const setAt = new Map(C.sets.map((s, i) => [s[0], i]));
  extrasOf = new Map();
  for (const [k, l] of Object.entries(C.extras || {})) { const i = setAt.get(+k); if (i != null) extrasOf.set(i, l.map(x => setAt.get(x)).filter(x => x != null)); }
  return {version: v, generated: GENERATED, history: HISTORY, sets: C.sets.length, printings: n, titles: Object.keys(C.titles).length};
}

// ---------- order ----------
// where a printing goes in a set's binder: the cards by number (volume by volume, the pre-release "P" ones after them),
// each card's parallels after it (one star, then two...), then the Action Point cards; sealed last
const partsOf = num => { const m = /^([a-z0-9]+)-([0-9a-z]?)-(ap)?(\d+)$/.exec(cardKey(num)); return m ? {t: m[1], v: m[2], ap: !!m[3], n: +m[4]} : null; };
function binderOrder(a, b) {
  const c = C.cards, sa = (c.kind[a] & 3) === 1, sb = (c.kind[b] & 3) === 1;
  if (sa || sb) return sa - sb || String(C.names[c.name[a]]).localeCompare(String(C.names[c.name[b]]));
  const x = partsOf(c.num[a]), y = partsOf(c.num[b]);
  if (!x || !y) return !x - !y || String(c.num[a]).localeCompare(String(c.num[b]));
  return (c.kind[a] & 3) - (c.kind[b] & 3) || x.t.localeCompare(y.t) || x.v.localeCompare(y.v) || x.n - y.n
    || starsOf(C.rarities[c.rar[a]]) - starsOf(C.rarities[c.rar[b]]) || C.names[c.name[a]].length - C.names[c.name[b]].length || c.id[a] - c.id[b];
}

// ---------- a printing ----------
// up to two other printings of the card whose photo can stand in for one TCGplayer has none of (the same art first: as
// many stars, then the same set)
function photosFor(r) {
  const c = C.cards, st = starsOf(C.rarities[c.rar[r]]);
  const near = x => (starsOf(C.rarities[c.rar[x]]) === st ? 2 : 0) + (c.set[x] === c.set[r] ? 1 : 0);
  return groups[groupOf[r]].rows.filter(x => x !== r && !(c.kind[x] & 4)).sort((a, b) => near(b) - near(a)).slice(0, 2).map(x => c.id[x]);
}
function product(r) {
  const c = C.cards, id = c.id[r], s = C.sets[c.set[r]], k = c.kind[r], num = c.num[r], bare = bareNumber(num), main = mainOf[c.set[r]];
  const prices = {}, raw = P.get(id);
  if (raw) for (let i = 0; i + 6 <= raw.length; i += 6) prices[EDS[raw[i]]] = {m: raw[i + 1], low: raw[i + 2], d1: raw[i + 3], d7: raw[i + 4], d30: raw[i + 5]};
  const title = titleOf(num) || s[6] || "";
  const out = {id, set: c.set[r], setId: s[0], setName: s[1], setCode: s[2], setDate: s[3], name: C.names[c.name[r]], number: num,
    code: bare, short: main && bare.startsWith(main) ? bare.slice(main.length) : bare,
    rarity: C.rarities[c.rar[r]], stars: starsOf(C.rarities[c.rar[r]]), kind: (k & 3) === 1 ? "sealed" : "card", tag: (k & 3) === 2 ? "ap" : undefined,
    type: C.types[c.type[r]], color: C.colors[c.color[r]], title, titleName: C.titles[title] || "", noPhoto: !!(k & 4), prices};
  // (its other printings' photos, after its own: for when its TCGplayer photo is marked wrong, or doesn't load. An
  // Action Point card's other printings are other pictures)
  if ((k & 3) === 0) { const a = photosFor(r); if (a.length) out.alt = a; }
  return out;
}
let SETS = null;
function sets() {
  return SETS || (SETS = C.sets.map((s, i) => ({i, id: s[0], name: s[1], code: s[2], date: s[3], cards: s[4], sealed: s[5], title: s[6] || "", titleName: C.titles[s[6]] || "",
    extras: (extrasOf.get(i) || []).map(x => C.sets[x][0])})));
}

// ---------- finding cards ----------
// what's typed for a rarity, on its own word: "sr**", "sr★", "ur" (one star or more, or SR, UR, SP: "r" and "c" alone
// are too short to be sure of)
const RARITY_WORD = /^(?:pc)?(?:c|u|r|sr|ur|sp|ap)[*★]{1,3}$|^(?:pc)?sr$|^ur$|^sp$/;
function search({q, limit = 80, cards = false}) {
  q = String(q || "").trim().toLowerCase().replace(/[‐-―]/g, "-");
  if (!q) return {sets: [], items: []};
  let rar = null;
  const ws = q.split(/\s+/);
  if (ws.length > 1) { const k = ws.findIndex(w => RARITY_WORD.test(w)); if (k >= 0) { rar = ws[k].replace(/\*/g, "★"); ws.splice(k, 1); q = ws.join(" "); } }
  const c = C.cards, out = [], seen = new Set();
  const add = r => { if (!seen.has(r) && (!cards || (c.kind[r] & 3) !== 1) && (rar == null || String(C.rarities[c.rar[r]]).toLowerCase() === rar)) { seen.add(r); out.push(r); } };
  // a card number, however it's typed: "UE01BT/BLC-1-085", "BLC-1-085", "blc 1 85", "blc1-085", "csm-1-ap01"; with
  // what it came in, that printing first
  let rest = q, from = "";
  const prod = /^(u[a-z]{0,2}\d{2}[a-z]{2}|uepr)(?:\s*[\/_-]\s*|\s+)(?=\S)/.exec(q);
  if (prod) { from = prod[1]; rest = q.slice(prod[0].length); }
  const num = /^([a-z0-9]{3})[\s-]*?([0-9p])[\s-]+(ap)?\s*(\d{1,3})$/.exec(rest) || /^([a-z][a-z0-9]{2})[\s-]*(\d)(ap)?(\d{2,3})$/.exec(rest);
  if (num) {
    const rows = byCard.get(num[1] + "-" + num[2] + "-" + (num[3] ? "ap" : "") + +num[4]) || [];
    rows.slice().sort((a, b) => (from ? (productOf(c.num[b]).toLowerCase() === from) - (productOf(c.num[a]).toLowerCase() === from) : 0) || c.set[a] - c.set[b] || starsOf(C.rarities[c.rar[a]]) - starsOf(C.rarities[c.rar[b]])).forEach(add);
  }
  // (a set or a title and the card's place in it: "ue01bt 85", "blc 85", "85 blc", "ue22bt ap01")
  const place = /^(ap)?\s*(\d{1,3})$/.exec(rest), pair = !from && /^([a-z0-9]{3,4})[\s-]+(ap)?(\d{1,3})$/.exec(q), rev = !from && /^(ap)?(\d{1,3})\s+([a-z0-9]{3,8})$/.exec(q);
  const inPlace = (test, ap, n) => { for (let r = 0; r < c.id.length; r++) { const x = (c.kind[r] & 3) !== 1 && test(r) && partsOf(c.num[r]); if (x && x.n === +n && x.ap === !!ap) add(r); } };
  if (from && place) inPlace(r => productOf(c.num[r]).toLowerCase() === from || String(C.sets[c.set[r]][2]).toLowerCase().split(" ")[0] === from, place[1], place[2]);
  if (pair) inPlace(r => titleOf(c.num[r]).toLowerCase() === pair[1], pair[2], pair[3]);
  if (rev) inPlace(r => titleOf(c.num[r]).toLowerCase() === rev[3] || String(C.sets[c.set[r]][2]).toLowerCase().split(" ")[0] === rev[3], rev[1], rev[2]);
  // a set: by its code ("UE01BT", "ue01"), its title's code ("BLC") or its name
  const p = plain(q), words = p.split(" ").filter(Boolean), matchSets = [];
  if (q.length >= 3) C.sets.forEach((s, i) => {
    const code = String(s[2]).toLowerCase(), nm = " " + plain(s[1]) + " " + plain(C.titles[s[6]] || "") + " ";
    const rank = code === q ? 0 : code.startsWith(q) ? 1 : String(s[6]).toLowerCase() === q ? 2 : words.length && words.every(w => nm.includes(" " + w)) ? 3 : -1;
    if (rank >= 0) matchSets.push([rank, i]);
  });
  matchSets.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  // names: every word in the card's name, title, color or version; its own name first
  if (words.length) {
    const hits = [];
    groups.forEach((g, i) => {
      // (a word that's a number: the card's place, "hitsugaya 85"; one that isn't the card's: only its printings that say
      // it, "hitsugaya winner")
      const own = words.filter(w => !g.text.includes(w) && !(/^\d{1,3}$/.test(w) && g.key.endsWith("-" + +w)));
      const rows = own.length ? g.rows.filter(r => own.every(w => versions[r].includes(w))) : g.rows;
      if (!rows.length) return;
      const inName = words.filter(w => g.name.includes(w)).length;
      hits.push([g.name === p ? 0 : g.name.startsWith(p) ? 1 : inName === words.length ? 2 : inName ? 3 : 4, -inName, rows[0], rows]);
    });
    hits.sort((a, b) => a[0] - b[0] || a[1] - b[1] || c.set[a[2]] - c.set[b[2]] || binderOrder(a[2], b[2]));
    for (const [, , , rows] of hits) { rows.forEach(add); if (out.length >= limit * 2) break; }
  }
  return {sets: matchSets.slice(0, 6).map(([, i]) => sets()[i]), items: out.slice(0, limit).map(product)};
}

// card numbers written out, one by one: "BLC-1-001-050, CSM-1-006, NIK-1-AP01 to AP06" (a range: from one place to
// another in the same volume; the "BLC-1-" of the second may be left off)
const RULE_CAP = 3000, RANGE_CAP = 500;
function numbersIn(text) {
  const out = [], t = String(text || "").replace(/[‐-―]/g, "-");
  const re = /(?:[A-Z0-9]+[\/_])?([A-Z0-9]{2,4})-(?:([0-9A-Z])-)?(AP)?(\d{1,3})(?!\d)(?:\s*(?:-|\bto\b)\s*(?:(?:[A-Z0-9]+[\/_])?\1-(?:\2-)?)?(AP)?(\d{1,3})(?![A-Z0-9-]))?/gi;
  let m;
  while ((m = re.exec(t))) {
    const head = m[1].toLowerCase() + "-" + (m[2] || "").toLowerCase() + "-" + (m[3] ? "ap" : ""), a = +m[4];
    if (m[6] == null) { out.push(head + a); continue; }
    const b = +m[6];
    for (let n = Math.min(a, b), k = 0; n <= Math.max(a, b) && k < RANGE_CAP; n++, k++) out.push(head + n);
  }
  return out;
}

// lines from a shop's order file: which printing each one is. {pid, number, rarity, name, set} -> product id or null
function match({rows}) {
  const c = C.cards, rarOf = r => String(C.rarities[c.rar[r]] || "").toLowerCase();
  return rows.map(x => {
    if (x.pid && byId.has(+x.pid)) return +x.pid;
    const want = String(x.rarity || "").toLowerCase().replace(/\*/g, "★").replace(/\s+/g, "");
    const set = plain(x.set), whole = String(x.name || "").toLowerCase().trim(), star = (/\(((?:pc)?(?:c|u|r|sr|ur|sp|ap)[*★]{1,3})\)/i.exec(whole) || [])[1];
    const pick = list => {
      let l = list || [];
      if (!l.length) return null;
      const narrow = f => { const y = l.filter(f); if (y.length) l = y; };
      narrow(r => String(C.names[c.name[r]]).toLowerCase() === whole);
      const r = want || (star ? star.toLowerCase().replace(/\*/g, "★") : "");
      if (r) { const y = l.filter(z => rarOf(z) === r); if (y.length) l = y; else if (l.length > 1) return null; }
      if (set) narrow(z => plain(C.sets[c.set[z]][1]) === set || plain(C.sets[c.set[z]][2]) === set || set.endsWith(plain(C.sets[c.set[z]][1])));
      const from = productOf(x.number).toLowerCase();
      if (from) narrow(z => productOf(c.num[z]).toLowerCase() === from);
      return c.id[l[0]];
    };
    const k = cardKey(x.number);
    if (k && byCard.has(k)) return pick(byCard.get(k));
    const gs = nameAt.get(plain(cleanName(x.name)));
    if (!gs) return null;
    const list = gs.flatMap(g => g.rows);
    // (a name alone can be many cards: only when it says which one, or there's just the one)
    return gs.length === 1 || list.some(r => String(C.names[c.name[r]]).toLowerCase() === whole) ? pick(list) : null;
  });
}

// ---------- the market: each set's sealed products and chase cards ----------
// what a printing sells for: its dearest finish's market price
function topPrice(id) {
  const raw = P.get(id);
  let best = null;
  if (raw) for (let i = 0; i + 6 <= raw.length; i += 6) if (raw[i + 1] != null && (best == null || raw[i + 1] > best)) best = raw[i + 1];
  return best;
}
// a sealed product's kind, from its name: pack, box (a booster box), case, or other (a starter deck, a deck display...)
const sealedKind = name => /\bcase\b/i.test(name) ? "case" : /booster (box|display)\b/i.test(name) || (/\bbox\b/i.test(name) && !/topper|storage|deck/i.test(name)) ? "box"
  : /\bpack\b/i.test(name) && !/bundle|blister|promo|event|judge|winner|tournament/i.test(name) ? "pack" : "other";
let MARKET = null;
// every set with something to show: {i, id, name, code, date, title, titleName, box, pack, case (each {id, m}), sealed
// (how many), top {id, m}}
function market() {
  if (MARKET) return MARKET;
  const c = C.cards, out = sets().map(s => Object.assign({}, s, {box: null, pack: null, case: null, sealed: 0, top: null}));
  const better = (cur, id, m) => !cur || (m || 0) > (cur.m || 0) ? {id, m} : cur;
  for (let r = 0; r < c.id.length; r++) {
    const s = out[c.set[r]], id = c.id[r], m = topPrice(id);
    if ((c.kind[r] & 3) === 1) {
      s.sealed++;
      const k = sealedKind(C.names[c.name[r]]);
      if (k !== "other") s[k] = better(s[k], id, m);
    } else if (m != null && (!s.top || m > s.top.m)) s.top = {id, m};
  }
  return (MARKET = out.filter(s => s.sealed || s.top));
}
// one set: its sealed products (packs, boxes, cases first) and its ten dearest cards (Action Point cards too)
function setMarket({i, n = 10}) {
  const rows = bySet[i] || [], c = C.cards, order = {pack: 0, box: 1, case: 2, other: 3};
  const sealed = rows.filter(r => (c.kind[r] & 3) === 1).map(r => Object.assign(product(r), {sealedKind: sealedKind(C.names[c.name[r]]), top: topPrice(c.id[r])}))
    .sort((a, b) => order[a.sealedKind] - order[b.sealedKind] || (b.top || 0) - (a.top || 0));
  const chase = rows.filter(r => (c.kind[r] & 3) !== 1).map(r => [r, topPrice(c.id[r])]).filter(x => x[1] != null)
    .sort((a, b) => b[1] - a[1]).slice(0, n).map(([r]) => product(r));
  return {sealed, chase};
}

// ---------- decks: a list you paste in, held against your cards ----------
// A deck's cards come by number, whatever printing: your copies of a card, any parallel or promo, count for it. A line
// with only a name counts when just one card has that name (most characters have several cards).
// a card's cheapest copy: {m (its lowest market price, any printing and finish), r (that printing: one with a photo if
// any is as cheap)}
function cheapestOf(rows) {
  const c = C.cards;
  let best = null, show = null;
  for (const r of rows) {
    if (show == null || ((c.kind[show] & 4) && !(c.kind[r] & 4))) show = r;
    const raw = P.get(c.id[r]);
    if (raw) for (let i = 0; i + 6 <= raw.length; i += 6) {
      const v = raw[i + 1] != null ? raw[i + 1] : raw[i + 2];
      if (v != null && v > 0 && (!best || v < best.m || (v === best.m && (c.kind[best.r] & 4) && !(c.kind[r] & 4)))) best = {m: v, r};
    }
  }
  return best || (show != null ? {m: null, r: show} : null);
}
const COPIES = 4, SIZE = 50, POINTS = 3;   // (a deck: 50 cards of one title, up to 4 of a number, and 3 Action Point cards beside it)
// a pasted list: {status: {need, have, short, cost, unpriced}, cards: [{key, number, name, n, have, owned, ap, type, color, m, p}],
// count, points, titles, colors, notes (what breaks a deck's rules), unknown (lines no card was found for, or many)}
function listDeck({text, owned}) {
  const c = C.cards, mine = new Map(), cards = new Map(), unknown = [];
  for (const [pid, q] of owned || []) { const r = byId.get(+pid); if (r != null && q > 0) mine.set(groupOf[r], (mine.get(groupOf[r]) || 0) + q); }
  for (const x of parseList(text)) {
    let g = null;
    if (x.key) { const rows = byCard.get(x.key); if (rows) g = groupOf[rows[0]]; else unknown.push({line: x.line, n: x.n, number: numberOf(x.key), many: 0}); }
    else {
      const gs = nameAt.get(plain(cleanName(x.name))) || [];
      if (gs.length === 1) g = groupOf[gs[0].rows[0]]; else unknown.push({line: x.line, n: x.n, name: x.name, many: gs.length});
    }
    if (g != null) cards.set(g, (cards.get(g) || 0) + x.n);
  }
  let need = 0, have = 0, short = 0, cost = 0, unpriced = 0, count = 0, points = 0;
  const out = [], titles = new Map(), colors = new Map(), notes = [];
  for (const [g, n] of cards) {
    const rows = groups[g].rows, r0 = rows[0], ap = (c.kind[r0] & 3) === 2, h = mine.get(g) || 0, ch = cheapestOf(rows), got = Math.min(h, n);
    if (ap) points += n; else count += n;
    need += n; have += got;
    if (got < n) { short++; if (ch && ch.m != null) cost += ch.m * (n - got); else unpriced += n - got; }
    const t = titleOf(c.num[r0]), color = C.colors[c.color[r0]];
    if (!ap) { titles.set(t, (titles.get(t) || 0) + n); if (color) colors.set(color, (colors.get(color) || 0) + n); if (n > COPIES) notes.push(n + " copies of " + groups[g].title + " (" + numberOf(groups[g].key) + "): a deck can have " + COPIES); }
    out.push({key: groups[g].key, number: numberOf(groups[g].key), name: groups[g].title, n, have: got, owned: h, ap, type: C.types[c.type[r0]], color, m: ch ? ch.m : null, p: product(ch.r)});
  }
  if (titles.size > 1) notes.push("Cards from " + titles.size + " titles (" + [...titles.keys()].join(", ") + "): a deck's cards all come from one");
  if (count && count !== SIZE && !unknown.length) notes.push(count + " cards: a deck has exactly " + SIZE);
  if (points > POINTS) notes.push(points + " Action Point cards: a deck has " + POINTS);
  const kind = x => x.ap ? 9 : ["Character", "Event", "Site"].indexOf(x.type) + 1 || 8;
  out.sort((a, b) => kind(a) - kind(b) || a.key.localeCompare(b.key, "en", {numeric: true}));
  const most = m => [...m].sort((a, b) => b[1] - a[1]).map(x => x[0]);
  return {status: {need, have, short, cost: Math.round(cost * 100) / 100, unpriced}, cards: out, count, points, titles: most(titles).map(t => ({code: t, name: C.titles[t] || t})), colors: most(colors), notes, unknown};
}

const handlers = {
  // every card number there is ("UE01BT/BLC-1-085"), once each: for matching what the camera reads to a real one
  codes: () => {
    const out = new Set(), c = C.cards;
    for (let r = 0; r < c.id.length; r++) if ((c.kind[r] & 3) !== 1 && /^[A-Z0-9]+\/[A-Z0-9-]+$/.test(c.num[r])) out.add(c.num[r]);
    return [...out];
  },
  listDeck, match, market, setMarket, load, sets, search,
  products: ({ids}) => ids.map(id => byId.has(id) ? product(byId.get(id)) : null),
  // the titles (anime and games) there are, by name: [{code, name, sets, cards}]
  titles: () => {
    const n = new Map();
    for (const s of C.sets) if (s[6]) { const x = n.get(s[6]) || {code: s[6], name: C.titles[s[6]] || s[6], sets: 0, cards: 0}; x.sets++; x.cards += s[4]; n.set(s[6], x); }
    return [...n.values()].sort((a, b) => a.name.localeCompare(b.name, "en", {sensitivity: "base"}));
  },
  // a checklist built from rules (rules.js describes them): {items, total, cards}
  rules: ({numbers = "", words = "", rarities = [], titles = [], colors = []}) => {
    const c = C.cards, w = plain(words).split(" ").filter(Boolean), typed = String(numbers || "").trim();
    const rar = new Set(rarities || []), tt = new Set(titles || []), col = new Set(colors || []);
    let rows = new Set();
    if (typed || w.length) {
      for (const k of numbersIn(numbers)) for (const r of byCard.get(k) || []) rows.add(r);
      // (words: in the card's name, or what TCGplayer adds to it: "Winner", "Serial Numbered", "Regionals")
      if (w.length) {
        const full = C.names.map(nm => " " + plain(nm) + " ");
        for (let r = 0; r < c.id.length; r++) if (w.every(x => full[c.name[r]].includes(x))) rows.add(r);
      }
    } else if (rar.size || tt.size || col.size) for (let r = 0; r < c.id.length; r++) rows.add(r);
    const out = [...rows].filter(r => (c.kind[r] & 3) !== 1 && (!rar.size || rar.has(C.rarities[c.rar[r]])) && (!tt.size || tt.has(titleOf(c.num[r]))) && (!col.size || col.has(C.colors[c.color[r]])));
    out.sort((a, b) => String(C.sets[c.set[a]][3] || "9").localeCompare(String(C.sets[c.set[b]][3] || "9")) || c.set[a] - c.set[b] || binderOrder(a, b));
    return {items: out.slice(0, RULE_CAP).map(product), total: out.length, cards: new Set(out.map(r => groupOf[r])).size};
  },
  // the rarities there are, the commonest first: [[rarity, printings]]
  rarities: () => {
    const c = C.cards, n = new Map();
    for (let r = 0; r < c.id.length; r++) if ((c.kind[r] & 3) !== 1) { const x = C.rarities[c.rar[r]]; if (x) n.set(x, (n.get(x) || 0) + 1); }
    return [...n].sort((a, b) => b[1] - a[1]);
  },
  // a set's printings in binder order; with extras (the ids of sets that go with it), theirs after its own, each marked
  // with the set it's from (linked: true)
  set: ({i, extras}) => {
    const own = (bySet[i] || []).map(product);
    if (!extras || !extras.length) return own;
    const at = new Map(C.sets.map((s, k) => [s[0], k])), more = [];
    for (const id of extras) { const k = at.get(id); if (k != null && k !== i) for (const r of bySet[k] || []) more.push(Object.assign(product(r), {linked: true})); }
    return own.concat(more);
  },
  // every printing of a card: its parallels and promos
  printings: ({id}) => { const r = byId.get(id); return r == null ? [] : groups[groupOf[r]].rows.map(product); },
  // all printings of these cards (a checklist of a card in every printing)
  named: ({ids}) => { const out = new Set(); for (const id of ids) { const r = byId.get(id); if (r != null) groups[groupOf[r]].rows.forEach(x => out.add(x)); } return [...out].map(product); },
  // the newest tournament decks (decks.json, tools/build_decks.py): {generated, source, decks}
  latest: async () => VERSION && VERSION.decks ? getJSON("decks.json", VERSION.decks) : null
};
self.onmessage = async e => {
  const {id, type, args} = e.data;
  try {
    if (type !== "load" && !C) throw new Error("not loaded");
    self.postMessage({id, result: await handlers[type](args || {})});
  } catch (err) {
    self.postMessage({id, error: String(err && err.message || err)});
  }
};
