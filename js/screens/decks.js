// Decks: your own deck lists, pasted in and held against your cards, and the newest tournament lists to paste from
// (decks.json, read each night from Union Arena Decklists' feed: names and links; the lists themselves are on its site).
// A deck's page: how much of it you have, what's missing and what that costs, whether it breaks a deck's rules (50 cards
// of one title, up to 4 of a number), the whole list as cards, and the missing ones onto your want list in one go.
import {html, useState, useEffect, useMemo, Icon, Energy, Sleeve, CardGrid, money, moneyBig, plural, fmtDate, toast, uid, tcgplayerUrl} from "../ui.js";
import {db, useDb, put, remove} from "../store.js";
import {listDeck, latestDecks, ownedFor, products, productNow, useDataInfo, COLORS} from "../data.js";
import {cardKey} from "../numbers.js";
import {back, go} from "../nav.js";

const STOCK_KEY = "uav.deckStock", VIEW_KEY = "uav.deckView";
const readLocal = (k, d) => { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } };
const keepLocal = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* (storage off: this visit only) */ } };
const ownedKey = owned => owned.map(x => x[0] + ":" + x[1]).join(",");
// your copies of a card count in any printing (graded ones stay in their slabs: not counted)
function useOwned(withStock) {
  const store = useDb();
  return useMemo(() => ownedFor(store.items, withStock), [store.items, withStock]);
}
const BANDAI = [["Top-placing decks", "The top four of each official Regional", "https://www.unionarena-tcg.com/na/decks/top-placing/"],
  ["Recommended decks by title", "Bandai's own deck for each anime", "https://www.unionarena-tcg.com/na/decks/titles/"]];
const FEED_SITE = "https://unionarenadecklists.com/";

// ---------- words ----------
const away = d => d.need - d.have, pct = d => d.need ? Math.round(100 * d.have / d.need) : 0;
export function placeText(n) { return n ? n + (n % 100 > 10 && n % 100 < 14 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th") : ""; }
// what's left to get: "$12.40 to finish"
function toFinish(d) {
  if (!away(d)) return html`<span class="deck-ready">Ready to play</span>`;
  const priced = away(d) - d.unpriced;
  return priced ? moneyBig(d.cost) + (d.unpriced ? "+" : "") + " to finish" : "No price yet";
}
// a deck in a line: "Purple · SOLO LEVELING · 50 cards"
const about = r => [r.colors.join(" and "), r.titles.map(t => t.name).join(" + "), plural(r.count, "card") + (r.points ? " + " + r.points + " Action Points" : "")].filter(Boolean).join(" · ");
const nameFor = r => [r.colors.length < 3 ? r.colors.join(" and ") : "", r.titles[0] ? r.titles[0].name : ""].filter(Boolean).join(" ") || "My deck";
const Colors = ({of}) => of.map(c => html`<${Energy} key=${c} color=${c}/>`);

// each of your decks against your cards: {id -> listDeck's answer}, worked out again when your cards or the deck change
function useMyDecks(owned) {
  const store = useDb(), info = useDataInfo();
  const [got, setGot] = useState({});
  const key = ownedKey(owned) + "|" + store.decks.map(d => d.id + ":" + d.mod).join(",");
  useEffect(() => {
    let live = true;
    Promise.all(store.decks.map(d => listDeck(d.text, owned).then(r => [d.id, r], () => [d.id, null]))).then(l => live && setGot(Object.fromEntries(l)));
    return () => { live = false; };
  }, [key, info.ready]);
  return got;
}

// ---------- the Decks tab ----------
export function DecksScreen({view}) {
  const [stock, setStock] = useState(() => readLocal(STOCK_KEY, true));
  const [adding, setAdding] = useState(null);   // ({name}: pasting a list in)
  const v = view === "latest" || view === "mine" ? view : readLocal(VIEW_KEY, "mine");
  useEffect(() => keepLocal(VIEW_KEY, v), [v]);
  const owned = useOwned(stock);
  const stockOn = on => { setStock(on); keepLocal(STOCK_KEY, on); };
  return html`<header class="top"><h1>Decks</h1><button class="icon-btn" type="button" aria-label="Add a deck" onClick=${() => setAdding({})}><${Icon} name="plus"/></button></header>
    <div class="seg deck-views" role="group" aria-label="Which decks">
      <button type="button" class="chip" aria-pressed=${v === "mine"} onClick=${() => go("decks/mine")}>My decks</button>
      <button type="button" class="chip" aria-pressed=${v === "latest"} onClick=${() => go("decks/latest")}>Tournament decks</button></div>
    ${v === "latest" ? html`<${LatestView} onPaste=${name => setAdding({name})}/>` : html`<${MineView} owned=${owned} onAdd=${() => setAdding({})}/>
      <div class="deck-foot hint"><p>Counting every printing of a card you have, parallels and promos too${stock ? ", your shop's stock included" : ", not your shop's stock"}. Graded copies aren't counted.
        <button class="link" type="button" onClick=${() => stockOn(!stock)}>${stock ? "Leave out shop stock" : "Count shop stock too"}</button></p></div>`}
    ${adding ? html`<${DeckEditor} start=${adding} onClose=${() => setAdding(null)}/>` : null}`;
}
function MineView({owned, onAdd}) {
  const store = useDb();
  const got = useMyDecks(owned);
  const decks = store.decks.slice().sort((a, b) => (b.added || 0) - (a.added || 0));
  if (!decks.length) return html`<div class="empty"><h2>Your decks</h2><p>Paste a deck list by its card numbers, and see how much of it your cards make, what's missing and what that costs.</p>
    <div class="btn-row" style="justify-content:center"><button class="btn btn-ink" type="button" onClick=${onAdd}><${Icon} name="plus"/>Paste a deck</button><a class="btn" href="#/decks/latest">See tournament decks</a></div></div>`;
  return html`<div class="rows">${decks.map(d => {
    const r = got[d.id], st = r && r.status;
    return html`<a class="row deck-row" key=${d.id} href=${"#/deck/" + encodeURIComponent(d.id)}>
      <span class="deck-row-text"><div class="row-title">${d.name || "Deck"}</div>
        <div class="row-sub">${r ? html`<${Colors} of=${r.colors}/>${about(r)}` : ""}</div>
        ${st ? html`<div class=${"bar" + (!away(st) ? " done" : "")} aria-hidden="true"><i style=${"width:" + pct(st) + "%"}></i></div>` : null}</span>
      <span class="row-end">${st ? html`<div class="num deck-n" aria-label=${st.have + " of " + st.need + " cards"}>${st.have}/${st.need}</div><div class="hint deck-cost">${toFinish(st)}</div>` : html`<div class="hint">…</div>`}</span></a>`;
  })}</div>`;
}

// ---------- tournament decks: the newest results, each to its list on its site; and Bandai's own pages ----------
function LatestView({onPaste}) {
  const info = useDataInfo();
  const [got, setGot] = useState(null);
  const [find, setFind] = useState(""), [color, setColor] = useState("");
  useEffect(() => { let live = true; latestDecks().then(r => live && setGot({r}), e => live && setGot({error: e.message})); return () => { live = false; }; }, [info.ready]);
  const r = got && got.r, t = find.trim().toLowerCase();
  const all = (r && r.decks) || [];
  const shown = all.filter(d => (!color || d.color === color) && (!t || d.name.toLowerCase().includes(t) || (d.event || "").toLowerCase().includes(t)));
  return html`<div class="rows deck-bandai">${BANDAI.map(([name, sub, url]) => html`<a class="row" key=${url} href=${url} target="_blank" rel="noopener"><${Icon} name="link"/>
      <span><div class="row-title">${name}</div><div class="row-sub">${sub}, on Bandai's site</div></span><${Icon} name="chevron"/></a>`)}</div>
    <div class="section-h"><h2>Newest results</h2>${r && r.generated ? html`<span class="hint">${fmtDate(r.generated)}</span>` : null}</div>
    <p class="hint" style="margin:-6px 0 12px">Open one, copy its list, then paste it here to see how much of it you have.</p>
    ${all.length ? html`<div class="search" style="margin:0 0 10px"><${Icon} name="search"/><input class="input" type="search" placeholder="A character or an event" value=${find} onInput=${e => setFind(e.target.value)} aria-label="Find a deck"/></div>
      <div class="seg" role="group" aria-label="Color" style="margin:0 0 14px"><button type="button" class="chip" aria-pressed=${!color} onClick=${() => setColor("")}>Every color</button>
        ${COLORS.map(c => html`<button type="button" class="chip" key=${c} aria-pressed=${color === c} onClick=${() => setColor(color === c ? "" : c)}><${Energy} color=${c}/>${c}</button>`)}</div>` : null}
    ${!got ? html`<p class="hint" role="status">Loading…</p>` : got.error ? html`<p class="hint">The results couldn't load (${got.error}). They load again when you reopen Union Arena Vault online.</p>`
      : !all.length ? html`<p class="hint">No results here yet. They come with the nightly card update.</p>`
      : !shown.length ? html`<p class="hint">No deck matches that.</p>` : null}
    <div class="rows">${shown.slice(0, 80).map(d => html`<div class="row latest-row" key=${d.url}>
      <a href=${d.url} target="_blank" rel="noopener"><div class="row-title"><${Energy} color=${d.color}/>${d.name}${d.place ? html` <span class=${"latest-place" + (d.place === 1 ? " first" : "")}>${placeText(d.place)}</span>` : null}</div>
        <div class="row-sub">${[d.event, d.date ? fmtDate(d.date) : ""].filter(Boolean).join(" · ")}</div></a>
      <button class="btn btn-quiet" type="button" aria-label=${"Paste the list of " + d.name} onClick=${() => onPaste([d.name, d.place ? placeText(d.place) : "", d.event].filter(Boolean).join(", "))}>Paste list</button></div>`)}</div>
    ${all.length ? html`<p class="hint deck-foot">Results and lists are from <a href=${FEED_SITE} target="_blank" rel="noopener">Union Arena Decklists</a>, read from its feed each night.</p>` : null}`;
}

// ---------- pasting a deck in, or changing one ----------
function DeckEditor({deck, start = {}, onClose}) {
  const [name, setName] = useState(deck ? deck.name : start.name || "");
  const [text, setText] = useState(deck ? deck.text : "");
  const [r, setR] = useState(null);
  useEffect(() => { const k = e => { if (e.key === "Escape") onClose(); }; addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, []);
  // (what it's read as, while you paste)
  useEffect(() => {
    let live = true;
    const k = setTimeout(() => text.trim() ? listDeck(text, []).then(x => live && setR(x), () => live && setR(null)) : setR(null), 200);
    return () => { live = false; clearTimeout(k); };
  }, [text]);
  const ok = r && r.cards.length > 0;
  const save = () => {
    const id = deck ? deck.id : uid();
    put("decks", Object.assign({}, deck || {added: Date.now()}, {id, name: name.trim() || nameFor(r), text}));
    toast(deck ? "Deck saved" : "Deck added");
    onClose();
    if (!deck) location.hash = "#/deck/" + encodeURIComponent(id);
  };
  return html`<div class="scrim" onClick=${onClose}></div>
    <div class="sheet" role="dialog" aria-modal="true" aria-labelledby="deckEdTitle">
      <div class="grabber"></div>
      <div class="sheet-head"><h2 id="deckEdTitle">${deck ? "Change the deck" : "Paste a deck"}</h2><button class="icon-btn" type="button" onClick=${onClose} aria-label="Close"><${Icon} name="close"/></button></div>
      <label class="field"><span>The list</span><textarea class="input deck-paste" rows="11" spellcheck="false" placeholder=${"4 UE15BT/EVA-1-020\n4x EVA-1-023\nEVA-1-041 x2\n…"}
        value=${text} onInput=${e => setText(e.target.value)}></textarea></label>
      <p class="hint" role="status">${!text.trim() ? "One card a line, its number and how many, whichever way round. Names after the number are fine."
        : !r ? "Reading it…" : !ok ? "No cards found in that. Each line needs a card's number, like EVA-1-020." : html`Read as <b>${about(r)}</b>${r.unknown.length ? ", and " + plural(r.unknown.length, "line") + " not found" : ""}.`}</p>
      <label class="field"><span>Name (optional)</span><input class="input" value=${name} placeholder=${ok ? nameFor(r) : "Purple SOLO LEVELING"} onInput=${e => setName(e.target.value)}/></label>
      <div class="btn-row"><button class="btn btn-ink" type="button" disabled=${!ok} onClick=${save}>${deck ? "Save" : "Add the deck"}</button>
        <button class="btn btn-quiet" type="button" onClick=${onClose}>Cancel</button></div>
    </div>`;
}

// ---------- one deck ----------
export function DeckScreen({id}) {
  const store = useDb(), info = useDataInfo();
  const [stock] = useState(() => readLocal(STOCK_KEY, true));
  const owned = useOwned(stock), key = ownedKey(owned);
  const deck = store.decks.find(d => d.id === id);
  const [got, setGot] = useState(null);
  const [editing, setEditing] = useState(false);
  useEffect(() => {
    if (!deck) return;
    let live = true;
    listDeck(deck.text, owned).then(r => live && setGot({r}), e => live && setGot({error: e.message}));
    return () => { live = false; };
  }, [id, deck && deck.mod, key, info.ready]);
  const [known, setKnown] = useState(0);   // (your wants' printings, once they're looked up: which cards they are)
  useEffect(() => { let live = true; products(store.wants.map(w => w.pid)).then(() => live && setKnown(k => k + 1)); return () => { live = false; }; }, [store.wants]);
  const wanted = useMemo(() => new Set(store.wants.map(w => productNow(w.pid)).filter(Boolean).map(p => cardKey(p.number))), [store.wants, known]);
  const head = html`<header class="top"><button class="icon-btn back" type="button" onClick=${() => back("decks/mine")} aria-label="Back"><${Icon} name="back"/></button>
    <h1>${deck ? deck.name : "Deck"}</h1></header>`;
  if (!deck) return html`${head}<p class="hint">That deck isn't here any more.</p><div class="btn-row"><a class="btn" href="#/decks/mine">Your decks</a></div>`;
  if (got && got.error) return html`${head}<p class="hint">The card list couldn't load (${got.error}).</p>`;
  if (!got) return html`${head}<p class="hint" role="status">Loading…</p>`;
  const r = got.r, d = r.status, missing = r.cards.filter(c => c.have < c.n), toWant = missing.filter(c => !wanted.has(c.key)), done = !away(d) && !r.unknown.length;
  const wantAll = () => {
    const undo = put("wants", toWant.map(c => ({id: uid(), pid: c.p.id, target: null, note: "For " + deck.name, added: new Date().toISOString()})));
    toast("Added " + plural(toWant.length, "card") + " to your want list", undo);
  };
  const copy = () => {
    const fine = () => toast("Deck list copied"), fail = () => toast("Couldn't copy here");
    try { navigator.clipboard.writeText(r.cards.map(c => c.n + " " + c.p.number + " " + c.name).join("\n")).then(fine, fail); } catch (e) { fail(); }
  };
  const drop = () => { back("decks/mine"); toast("Deck removed", remove("decks", [deck.id])); };
  const kinds = [["Characters", c => !c.ap && c.type !== "Event" && c.type !== "Site"], ["Events", c => !c.ap && c.type === "Event"], ["Sites", c => !c.ap && c.type === "Site"], ["Action Points", c => c.ap]];
  return html`${head}
    <p class="hint deck-where"><${Colors} of=${r.colors}/>${about(r)}</p>
    ${r.unknown.length ? html`<div class="deck-unknown"><p><b>${plural(r.unknown.length, "line")} not read as a card.</b> Add the card's number to each.</p>
      <ul>${r.unknown.slice(0, 8).map(x => html`<li>${x.line.length > 60 ? x.line.slice(0, 60) + "…" : x.line}<small>${x.number ? "No card has the number " + x.number : x.many ? x.many + " cards have that name" : "No card has that name"}</small></li>`)}</ul>${r.unknown.length > 8 ? html`<p>And ${r.unknown.length - 8} more.</p>` : null}</div>` : null}
    ${r.notes.length ? html`<div class="deck-unknown deck-rules"><p><b>Not a legal deck yet.</b></p><ul>${r.notes.map(n => html`<li>${n}</li>`)}</ul></div>` : null}
    <div class="deck-have">
      <div class="deck-have-n"><b class="num">${d.have}</b> of ${d.need} cards are yours <span class="hint">${pct(d)}%</span></div>
      <div class=${"bar" + (!away(d) ? " done" : "")} aria-hidden="true"><i style=${"width:" + pct(d) + "%"}></i></div>
      <p>${done ? "You have every card in it. Time to sleeve it up." : away(d) ? html`Missing ${plural(away(d), "card")}${d.short !== away(d) ? " (" + d.short + (d.short === 1 ? " card, more than once)" : " different ones)") : ""}${away(d) > d.unpriced ? html`, about <b>${moneyBig(d.cost)}</b>${d.unpriced ? "+" : ""} to finish at the cheapest copies` : ""}.` : "You have every card that was read."}</p>
      <div class="btn-row">
        ${toWant.length ? html`<button class="btn btn-ink" type="button" onClick=${wantAll}>Add ${toWant.length === missing.length ? "what's missing" : plural(toWant.length, "missing card")} to your want list</button>`
          : missing.length ? html`<span class="hint deck-wanted">What's missing is on your want list.</span>` : null}
        <button class="btn" type="button" onClick=${copy}>Copy the list</button>
        <button class="btn btn-quiet" type="button" onClick=${() => setEditing(true)}>Change the list</button>
        <button class="btn btn-quiet" type="button" onClick=${drop}><${Icon} name="trash"/>Remove</button></div></div>
    ${missing.length ? html`<section class="section-h"><h2>What you're missing</h2><span class="hint">${plural(away(d), "card")}</span></section>
      <div class="rows">${missing.map(c => html`<${MissingRow} key=${c.key} c=${c}/>`)}</div>` : null}
    ${kinds.map(([title, is]) => { const l = r.cards.filter(is); return l.length ? html`<${DeckGrid} key=${title} title=${title} cards=${l}/>` : null; })}
    ${editing ? html`<${DeckEditor} deck=${deck} onClose=${() => setEditing(false)}/>` : null}`;
}
function MissingRow({c}) {
  const need = c.n - c.have;
  return html`<div class="row"><a href=${"#/card/" + c.p.id} style="width:40px;display:block"><${Sleeve} p=${c.p}/></a>
    <span style="min-width:0"><a href=${"#/card/" + c.p.id} style="text-decoration:none"><div class="row-title">${c.name}</div></a>
      <div class="row-sub">${c.number} · Need ${need}${c.have ? " more (you have " + c.have + " of " + c.n + ")" : ""}</div></span>
    <span class="row-end">${c.m != null ? html`<div class="num">${money(c.m * need)}</div>${need > 1 ? html`<div class="hint">${money(c.m)} each</div>` : null}` : html`<div class="hint">No price</div>`}
      <a class="hint" href=${tcgplayerUrl(c.p)} target="_blank" rel="noopener">Buy</a></span></div>`;
}
// the list as cards: how many it plays on each; the ones you're short of dimmed
function DeckGrid({title, cards}) {
  const n = cards.reduce((t, c) => t + c.n, 0), have = cards.reduce((t, c) => t + c.have, 0);
  return html`<section class="section-h"><h2>${title} (${n})</h2><span class="hint">${have === n ? "All yours" : have + " of " + n + " yours"}</span></section>
    <${CardGrid} items=${cards} min=${70} keyOf=${c => c.key} renderItem=${c => {
      const short = c.have < c.n;
      return html`<a class=${"tile deck-tile" + (short ? " short" : "")} href=${"#/card/" + c.p.id}><${Sleeve} p=${c.p} qty=${c.n}/><div class="tile-meta"><div class="tile-name">${c.name}</div>
        <div class=${"tile-sub" + (short ? " deck-short" : "")}>${!short ? (c.n > 1 ? "Have all " + c.n : "Have it") : c.have ? "Have " + c.have + " of " + c.n : "Missing"}</div></div></a>`;
    }}/>`;
}

// ---------- on a card's page: your decks it's in ----------
export function InDecks({p}) {
  const store = useDb();
  const owned = useOwned(readLocal(STOCK_KEY, true));
  const got = useMyDecks(owned), key = cardKey(p.number);
  const rows = store.decks.map(d => ({d, c: got[d.id] && got[d.id].cards.find(c => c.key === key)})).filter(x => x.c);
  if (!key || !rows.length) return null;
  const have = rows[0].c.owned, most = Math.max(...rows.map(x => x.c.n));
  return html`<div class="section-h"><h2>In your decks</h2><span class="hint">You have ${have === 1 ? "1 copy" : have + " copies"}${have < most ? ", " + (most - have) + " short" : ""}</span></div>
    <div class="rows">${rows.map(({d, c}) => html`<a class="row in-deck-row" key=${d.id} href=${"#/deck/" + encodeURIComponent(d.id)}><span><div class="row-title">${d.name}</div></span>
      <span class="row-end"><div class="num">×${c.n}</div></span></a>`)}</div>`;
}
