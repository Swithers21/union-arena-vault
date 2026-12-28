// Checklists of your own built from rules, so they keep themselves up to date. Kept on the checklist as
//   rules  {numbers, words, titles, colors, rarities}: every printing with one of these card numbers (ranges work:
//          "BLC-1-001-050"), or whose name has these words (TCGplayer's whole name: "Winner", "Serial Numbered" find
//          those versions); only of these animes, colors and rarities, if any are picked (just those: every printing).
import {html, useState, useEffect, Icon, Energy, Sleeve, cleanName, plural, toast} from "../ui.js";
import {put} from "../store.js";
import {ruleCards, rarityCounts, rarityRank, titles, COLORS} from "../data.js";

export const TEMPLATES = [
  {name: "Every ★★★ card", rules: {rarities: ["SR★★★", "PcSR★★★", "U★★★"]}},
  {name: "Every ★★ card", rules: {rarities: ["SR★★", "PcSR★★", "R★★", "U★★", "C★★"]}},
  {name: "Every Union Rare", rules: {rarities: ["UR"]}},
  {name: "Winner cards", rules: {words: "Winner"}},
  {name: "Serial-numbered cards", rules: {words: "Serial Numbered"}},
  {name: "Every Action Point card", rules: {rarities: ["AP", "AP★"]}},
];
export const hasRules = r => !!r && (!!String(r.numbers || "").trim() || !!String(r.words || "").trim() || ["rarities", "titles", "colors"].some(k => (r[k] || []).length > 0));
// the rarities offered first (the rest behind "More rarities")
const MAIN_RARITIES = ["C", "U", "R", "SR", "R★", "SR★", "SR★★", "SR★★★", "UR", "AP"];
const and = parts => parts.length > 1 ? parts.slice(0, -1).join(", ") + " and " + parts[parts.length - 1] : parts[0] || "";
// the rules in words: "Names with “Ichigo”, in SR★ and SR★★." or "Every purple SR★★ of SOLO LEVELING."
export function rulesSummary(r, names) {
  if (!hasRules(r)) return "";
  const what = [String(r.numbers || "").trim() ? "the card numbers you listed" : "", String(r.words || "").trim() ? "names with “" + r.words.trim() + "”" : ""].filter(Boolean);
  const rar = r.rarities || [], col = (r.colors || []).map(c => c.toLowerCase()), of = (r.titles || []).map(t => (names && names.get(t)) || t);
  const s = what.length ? and(what) + (col.length ? ", " + and(col) : "") + (rar.length ? ", in " + and(rar) : ", in every rarity") + (of.length ? ", from " + and(of) : "")
    : "every " + [and(col), rar.length ? and(rar) : "card"].filter(Boolean).join(" ") + (of.length ? " from " + and(of) : "");
  return s.charAt(0).toUpperCase() + s.slice(1) + ".";
}
// the animes' names by their codes, once they're here
export function useTitles() {
  const [all, setAll] = useState([]);
  useEffect(() => { titles().then(setAll); }, []);
  return all;
}

export function RulesEditor({rules, onChange}) {
  const [all, setAll] = useState([]);
  const [more, setMore] = useState(false);
  useEffect(() => { rarityCounts().then(x => setAll(x.map(([name]) => name).sort((a, b) => rarityRank(b) - rarityRank(a)))); }, []);
  const r = rules || {}, picked = r.rarities || [];
  const shown = more ? all : all.filter(x => MAIN_RARITIES.includes(x) || picked.includes(x));
  const set = (k, v) => onChange(Object.assign({}, r, {[k]: v}));
  const animes = useTitles();
  const pick = (k, x) => { const cur = r[k] || []; set(k, cur.includes(x) ? cur.filter(y => y !== x) : cur.concat(x)); };
  const toggle = x => pick("rarities", x);
  return html`<div class="rules">
    <label class="field"><span>Card numbers</span>
      <textarea class="input" rows="3" placeholder="BLC-1-001-020, CSM-1-006" value=${r.numbers || ""} onInput=${e => set("numbers", e.target.value)} aria-label="Card numbers"></textarea></label>
    <p class="hint">Each card's parallels and promos too. For a run of them: BLC-1-001-020.</p>
    <label class="field"><span>Names with</span>
      <input class="input" placeholder="Ichigo Kurosaki, or Winner" value=${r.words || ""} onInput=${e => set("words", e.target.value)} aria-label="Names with"/></label>
    <p class="hint">Every printing whose name has these words, including new ones as they come out. TCGplayer's versions count too: Winner, Regionals, Serial Numbered, Box Topper.</p>
    ${animes.length ? html`<label class="field"><span>Only these anime</span><select class="input" aria-label="Add an anime" value="" onChange=${e => { if (e.target.value) pick("titles", e.target.value); e.target.value = ""; }}>
        <option value="">${(r.titles || []).length ? "Add another…" : "Every anime"}</option>${animes.filter(a => !(r.titles || []).includes(a.code)).map(a => html`<option value=${a.code}>${a.name}</option>`)}</select></label>
      ${(r.titles || []).length ? html`<div class="seg" style="margin:-6px 0 14px">${r.titles.map(c => html`<button type="button" class="chip" key=${c} aria-pressed="true" aria-label=${"Take off " + c} onClick=${() => pick("titles", c)}>${(animes.find(a => a.code === c) || {name: c}).name} ×</button>`)}</div>` : null}` : null}
    <div class="field"><span>Only these colors</span><div class="seg" role="group" aria-label="Only these colors">${COLORS.map(c => html`<button type="button" class="chip" key=${c} aria-pressed=${(r.colors || []).includes(c)} onClick=${() => pick("colors", c)}><${Energy} color=${c}/>${c}</button>`)}</div></div>
    <div class="field"><span>Only these rarities</span>
      <div class="seg" role="group" aria-label="Only these rarities">${shown.map(x => html`<button type="button" class="chip" key=${x} aria-pressed=${picked.includes(x)} onClick=${() => toggle(x)}>${x}</button>`)}
        ${all.length > shown.length || more ? html`<button type="button" class="chip chip-more" onClick=${() => setMore(!more)}>${more ? "Fewer rarities" : "More rarities"}</button>` : null}</div></div>
    <p class="hint">${picked.length ? "Only " + and(picked) + "." : "None picked: every rarity."}</p>
  </div>`;
}

// what the rules find: how many, and the first few
export function RulesPreview({rules}) {
  const [got, setGot] = useState(null);
  const key = JSON.stringify(rules || {});
  useEffect(() => {
    if (!hasRules(rules)) { setGot(null); return; }
    let live = true;
    const t = setTimeout(() => ruleCards(rules).then(r => live && setGot(r)), 200);
    return () => { live = false; clearTimeout(t); };
  }, [key]);
  if (!hasRules(rules)) return null;
  if (!got) return html`<p class="hint rules-found">Finding the cards…</p>`;
  return html`<div class="rules-found">
    <p><b>${got.total ? plural(got.total, "printing") : "Nothing matches yet"}</b>${got.total ? " of " + plural(got.cards, "card") : ""}${got.total > got.items.length ? ". The first " + got.items.length.toLocaleString() + " are shown." : ""}</p>
    ${got.items.length ? html`<div class="rules-peek">${got.items.slice(0, 12).map(p => html`<div class="rules-peek-card" key=${p.id} title=${cleanName(p.name) + " (" + (p.number || p.setCode) + ")"}><${Sleeve} p=${p}/></div>`)}</div>` : null}
  </div>`;
}

// changing an existing checklist's rules
export function RulesSheet({list, onClose}) {
  const [rules, setRules] = useState(list.rules || {});
  const save = () => {
    const o = Object.assign({}, list);
    if (hasRules(rules)) o.rules = rules; else delete o.rules;
    toast("Checklist updated", put("lists", o));
    onClose();
  };
  return html`<div class="scrim" onClick=${onClose}></div>
    <div class="sheet" role="dialog" aria-modal="true" aria-labelledby="rulesTitle">
      <div class="grabber"></div>
      <div class="sheet-head"><h2 id="rulesTitle">What's in it</h2><button class="icon-btn" type="button" onClick=${onClose} aria-label="Close"><${Icon} name="close"/></button></div>
      <${RulesEditor} rules=${rules} onChange=${setRules}/>
      <${RulesPreview} rules=${rules}/>
      <p class="hint">Cards you added one at a time with + stay in too.</p>
      <div class="btn-row"><button class="btn btn-ink" type="button" onClick=${save}>Save</button><button class="btn btn-quiet" type="button" onClick=${onClose}>Cancel</button></div>
    </div>`;
}
