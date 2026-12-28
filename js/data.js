// The card data, asked of the background helper (worker.js). Products come back as
// {id, set, setId, setName, setCode, setDate, name, number ("UE01BT/BLC-1-085"), code ("BLC-1-085"), short ("085", in
// its set's own list), rarity ("SR★★"), stars, kind: card|sealed, tag: ap (an Action Point card) or none, type
// (Character, Event, Site), color, title ("BLC"), titleName, noPhoto (TCGplayer has no photo of it), alt (other
// printings whose photo can stand in), prices: {finish: {m, low, d1, d7, d30}}} (finishes: Normal, Foil)
import {useState, useEffect} from "./ui.js";
import {cleanName} from "./numbers.js";
import {gradedPrice} from "./pricecharting.js";

const worker = new Worker(new URL("./worker.js", import.meta.url), {type: "module"});
let seq = 0;
const waiting = new Map();
worker.onmessage = e => {
  const {id, result, error} = e.data, w = waiting.get(id);
  if (!w) return;
  waiting.delete(id);
  if (error) w.reject(new Error(error)); else w.resolve(result);
};
const ask = (type, args) => new Promise((resolve, reject) => { const id = ++seq; waiting.set(id, {resolve, reject}); worker.postMessage({id, type, args}); });

const cache = new Map();
const keep = list => { for (const p of list) if (p) cache.set(p.id, p); return list; };
export let info = {ready: false, error: null};
let infoVersion = 0;
const subs = new Set();
export const ready = (async () => {
  let known = null;
  try { known = JSON.parse(localStorage.getItem("uav.dataVersion") || "null"); } catch (e) { /* (none) */ }
  try {
    const r = await ask("load", {known});
    try { localStorage.setItem("uav.dataVersion", JSON.stringify(r.version)); } catch (e) { /* (storage off) */ }
    info = Object.assign({ready: true, error: null}, r);
  } catch (e) {
    info = {ready: false, error: e.message};
  }
  infoVersion++;
  subs.forEach(f => f());
  return info;
})();
export function useDataInfo() {
  const [, force] = useState(0);
  const seen = infoVersion;   // (loaded between drawing and listening: drawn again)
  useEffect(() => { const f = () => force(v => v + 1); subs.add(f); if (infoVersion !== seen) f(); return () => subs.delete(f); }, []);
  return info;
}

export const productNow = id => cache.get(id);
export async function products(ids) {
  const need = [...new Set(ids)].filter(id => !cache.has(id));
  if (need.length) { await ready; if (info.ready) keep(await ask("products", {ids: need})); }
  return ids.map(id => cache.get(id) || null);
}
export async function search(q, opts) { await ready; if (!info.ready) return {sets: [], items: []}; const r = await ask("search", Object.assign({q}, opts)); keep(r.items); return r; }
let setsP = null;
export const sets = () => setsP || (setsP = ready.then(() => info.ready ? ask("sets") : []));
let titlesP = null;
export const titles = () => titlesP || (titlesP = ready.then(() => info.ready ? ask("titles") : []));
export async function setCards(i, extras) { await ready; return info.ready ? keep(await ask("set", {i, extras})) : []; }
export async function printings(id) { await ready; return info.ready ? keep(await ask("printings", {id})) : []; }
let marketP = null;
export const market = () => marketP || (marketP = ready.then(() => info.ready ? ask("market") : []));
export async function setMarket(i) { await ready; if (!info.ready) return {sealed: [], chase: []}; const r = await ask("setMarket", {i}); keep(r.sealed); keep(r.chase); return r; }
// a printing's dearest edition (what a chase card or a box sells for)
export function topPriceOf(p) {
  if (!p || !p.prices) return null;
  let best = null;
  for (const e in p.prices) if (p.prices[e].m != null && (!best || p.prices[e].m > best.m)) best = Object.assign({ed: e}, p.prices[e]);
  return best;
}
export async function matchRows(rows) { await ready; return info.ready ? ask("match", {rows}) : rows.map(() => null); }
// a checklist built from rules: {items, total (printings matched), cards (different cards)}
export async function ruleCards(rules) { await ready; if (!info.ready) return {items: [], total: 0, cards: 0}; const r = await ask("rules", rules || {}); keep(r.items); return r; }
export async function rarityCounts() { await ready; return info.ready ? ask("rarities", {}) : []; }
// your copies by card, for decks: [[product id, copies]] (your shop's stock too, or not; graded ones stay in their slabs)
export function ownedFor(items, withStock) {
  const n = new Map();
  for (const x of items) if (!x.grade && !x.grading && (withStock || !x.stock) && x.qty > 0) n.set(x.pid, (n.get(x.pid) || 0) + x.qty);
  return [...n].sort((a, b) => a[0] - b[0]);
}
// a deck list you pasted in, against your cards (worker.js: listDeck)
export async function listDeck(text, owned) {
  await ready;
  if (!info.ready) throw new Error(info.error || "no card data yet");
  const r = await ask("listDeck", {text, owned});
  keep(r.cards.map(c => c.p).filter(Boolean));
  return r;
}
// the newest tournament decks: {generated, source, decks}, or null when they aren't here yet
export async function latestDecks() { await ready; if (!info.ready) throw new Error(info.error || "no card data yet"); return ask("latest"); }
// every card number there is, once each (worker.js: codes); kept after the first ask
let codesP = null;
export const allCodes = () => codesP || (codesP = ready.then(() => info.ready ? ask("codes", {}) : []).then(l => new Set(l), e => { codesP = null; throw e; }));
export async function named(ids) { await ready; return info.ready ? keep(await ask("named", {ids})) : []; }

// The products for these ids, once they're here: a Map, empty until then
export function useProducts(ids) {
  const key = ids.join(",");
  const [, force] = useState(0);
  // (some not here when drawn: drawn again once they are, even when another screen's look-up brought them first)
  const missing = ids.some(id => !cache.has(id));
  useEffect(() => {
    if (ids.every(id => cache.has(id))) { if (missing) force(v => v + 1); return; }
    let live = true;
    products(ids).then(() => live && force(v => v + 1));
    return () => { live = false; };
  }, [key, missing]);
  return cache;
}

// What a copy is worth: its finish's market price (Normal or Foil), else the first finish with a price
const ED_ORDER = ["Normal", "Foil"];
export function priceOf(p, ed) {
  if (!p || !p.prices) return null;
  if (ed && p.prices[ed] && p.prices[ed].m != null) return Object.assign({ed}, p.prices[ed]);
  for (const e of ED_ORDER.concat(Object.keys(p.prices))) if (p.prices[e] && p.prices[e].m != null) return Object.assign({ed: e}, p.prices[e]);
  return null;
}
// where a printing's price is from, for a line under it
export const priceFrom = (p, pr) => pr ? "TCGplayer market price" + (p.kind === "sealed" ? "" : ", " + pr.ed) : "No TCGplayer price yet";
// a printing's finishes to pick from: the ones it has a price in (nearly every card comes in just one); with no price
// yet, Normal and Foil, the likelier first (a sealed product has none)
export function editionsOf(p) {
  if (!p) return [];
  const priced = Object.keys(p.prices || {}).sort((a, b) => (ED_ORDER.indexOf(a) + 1 || 9) - (ED_ORDER.indexOf(b) + 1 || 9));
  if (priced.length) return priced;
  if (p.kind === "sealed") return [];
  return p.stars || /^(Pc|SR|UR|SP|R$)/.test(p.rarity || "") ? ["Foil", "Normal"] : ["Normal", "Foil"];
}
// played copies are worth less than near mint ones (TCGplayer's market price is for near mint)
export const CONDITIONS = [["NM", "Near Mint", 1], ["LP", "Lightly Played", .85], ["MP", "Moderately Played", .7], ["HP", "Heavily Played", .5], ["DMG", "Damaged", .3]];
export const condFactor = c => (CONDITIONS.find(x => x[0] === c) || CONDITIONS[0])[2];
export const condName = c => (CONDITIONS.find(x => x[0] === c) || CONDITIONS[0])[1];
// (a graded copy: PriceCharting's price for its company and grade, when there is one; else the raw price)
export function copyValue(item, p) {
  if (item.grade) { const g = gradedPrice(p, item.ed, item.grade); if (g != null) return g; }
  const pr = priceOf(p, item.ed);
  return pr ? pr.m * (item.grade ? 1 : condFactor(item.cond)) : null;
}

// The set a printing belongs to, and when that came out
export const setOf = p => p.setName || "";
export const setDateOf = p => p.setDate || "";
// The rarities, the rarest first. One this list doesn't know goes just above Rare.
export const RARITY_ORDER = ["SR★★★", "PcSR★★★", "U★★★", "SR★★", "PcSR★★", "R★★", "U★★", "C★★", "SP★", "SP", "UR★", "UR", "AP★", "SR★", "PcSR★", "R★", "PcR★", "U★", "C★", "PcC★",
  "SR", "PcSR", "R", "PcR", "U", "PcU", "C", "PcC", "AP"];
export function rarityRank(r) {
  const i = RARITY_ORDER.indexOf(r || "");
  if (i >= 0) return i;
  if (!r) return RARITY_ORDER.length + 1;   // (no rarity: sealed product and the like, last)
  return RARITY_ORDER.indexOf("R") - .5;
}
export const COLORS = ["Red", "Blue", "Green", "Yellow", "Purple"];
export const inSet = (a, b) => (a.number ? 0 : 1) - (b.number ? 0 : 1) || (a.tag ? 1 : 0) - (b.tag ? 1 : 0) || String(a.code || "").localeCompare(String(b.code || ""), "en", {numeric: true}) ||
  (a.stars || 0) - (b.stars || 0) || cleanName(a.name).localeCompare(cleanName(b.name));
// [{p, ...}] grouped by set, the newest set first: [{name, date, items}]
export function bySet(list) {
  const groups = new Map();
  for (const x of list) {
    const k = setOf(x.p);
    if (!groups.has(k)) groups.set(k, {name: k, date: "", items: []});
    const g = groups.get(k);
    if (setDateOf(x.p) > g.date) g.date = setDateOf(x.p);
    g.items.push(x);
  }
  return [...groups.values()].map(g => (g.items.sort((a, b) => inSet(a.p, b.p)), g)).sort((a, b) => b.date.localeCompare(a.date) || a.name.localeCompare(b.name));
}
