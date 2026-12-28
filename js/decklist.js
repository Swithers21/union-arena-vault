// ---------- a deck list you paste in ----------
// One card a line, its number and how many, however a site writes them: "4 UE15BT/EVA-1-020", "4x EVA-1-020 Rei
// Ayanami", "UE15BT_EVA-1-020 4x", "EVA-1-020 x4", "Rei Ayanami (EVA-1-020) ×4"; or all on one line. A line with no
// number is a name ("4 Rei Ayanami"). Headings ("Characters (37)", "Total: 50 cards") and notes are passed over.
import {cardKey} from "./numbers.js";

const NUM = /(?:\b(U[A-Z]{0,2}\d{2}[A-Z]{2}|UEPR)\s*\/\s*)?\b([A-Z0-9]{3}-(?:[0-9A-Z]-)?(?:AP)?\d{2,3})(?:_?[Pp]\d*|[*★]+)?(?![A-Z0-9])/gi;
// [{key (the card, by its number) or name, n, line}], in the order they come
export function parseList(text) {
  const out = [];
  for (const raw of String(text || "").replace(/\r/g, "").replace(/[‐-―]/g, "-").replace(/\b(U[A-Z]{0,2}\d{2}[A-Z]{2}|UEPR)_/gi, "$1/").split("\n")) {
    const line = raw.trim();
    if (!line || /^(\/\/|#)/.test(line)) continue;
    const found = [...line.matchAll(NUM)].map(m => ({key: cardKey(m[2]), at: m.index, end: m.index + m[0].length})).filter(x => x.key);
    if (found.length) {
      // (how many: beside the number, before it or after it. With several cards on the line, the first says which side)
      const before = i => /(?:^|[\s,;|(\[])(\d{1,2})\s*[x×]?\s*[(\[|,:-]?\s*$/i.exec(line.slice(i ? found[i - 1].end : 0, found[i].at));
      const after = i => /^\s*[)\]|,:-]?\s*(?:[x×]\s*(\d{1,2})|(\d{1,2})\s*[x×]?)(?=$|[\s,;|)\]])/i.exec(line.slice(found[i].end, i + 1 < found.length ? found[i + 1].at : undefined));
      const lead = /^\s*(\d{1,2})\s*[x×]?\s+\S/i.exec(line), tail = /(?:[x×]\s*(\d{1,2})|\s(\d{1,2})\s*[x×]?)\s*$/i.exec(line.slice(found[found.length - 1].end));
      const leads = !!before(0) || (found.length === 1 && !!lead);
      found.forEach((x, i) => {
        const b = before(i), a = after(i), one = found.length === 1;
        const n = leads ? (one && lead && lead[1]) || (b && b[1]) || (a && (a[1] || a[2])) : (a && (a[1] || a[2])) || (one && tail && (tail[1] || tail[2]));
        out.push({key: x.key, n: Math.max(1, Math.min(99, +n || 1)), line});
      });
      continue;
    }
    // (a name: only with how many before or after it, so a heading or a deck's name isn't taken for a card)
    const m = /^(\d{1,2})\s*[x×]?\s+(.+)$/i.exec(line) || (/^(.+?)\s+[x×]\s*(\d{1,2})$/i.exec(line) || []).slice(0, 3);
    if (!m || m.length < 3) continue;
    const [n, name] = /^\d{1,2}$/.test(m[1]) ? [m[1], m[2]] : [m[2], m[1]];
    if (/^(cards?|characters?|events?|sites?|action points?|total|main deck)\b/i.test(name) || !/[a-z]/i.test(name)) continue;
    out.push({name: name.trim(), n: +n, line});
  }
  return out;
}
