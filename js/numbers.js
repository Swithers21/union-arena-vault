// Union Arena card numbers, shared by the app and its background helper. "UE01BT/BLC-1-085" is the product a card came
// in (UE01BT), then the card itself: its title (BLC, Bleach), volume (1) and place (085). Every printing of a card, its
// parallels (SR★, SR★★) and promos ("UEPR/BLC-1-085"), has the same number after the slash. Action Point cards are
// numbered apart ("UE22BT/CSM-1-AP01"), and a few promos have no volume ("UEPR/YYH-AP01").

// a number's card, as a key: "UEPR/BLC-1-085" -> "blc-1-85"; "CSM-1-AP01" -> "csm-1-ap1"; "YYH-AP01" -> "yyh--ap1"; ""
// when it isn't a card's number
export function cardKey(num) {
  const s = String(num || "").trim().toUpperCase().replace(/[‐-―]/g, "-").replace(/[*★]+$/, "").replace(/^.*[\/_]/, "");
  const m = /^([A-Z0-9]{2,4})-(?:([0-9A-Z])-)?(AP)?(\d{1,3})$/.exec(s);
  return m ? m[1].toLowerCase() + "-" + (m[2] || "").toLowerCase() + "-" + (m[3] ? "ap" : "") + +m[4] : "";
}
// what it came in: "UE01BT/BLC-1-085" -> "UE01BT"
export const productOf = num => (/^([A-Z0-9]+)[\/_]/i.exec(String(num || "").trim()) || [])[1] || "";
// the card's own number, without what it came in: "BLC-1-085"
export const bareNumber = num => String(num || "").replace(/^[A-Z0-9]+[\/_]/i, "");
// its title: "BLC"
export const titleOf = num => (/^([A-Z0-9]{2,4})-/i.exec(bareNumber(num)) || [])[1] || "";
// the number written out from its key: "blc-1-85" -> "BLC-1-085"
export function numberOf(key) {
  const m = /^([a-z0-9]+)-([0-9a-z]?)-(ap)?(\d+)$/.exec(key || "");
  return m ? m[1].toUpperCase() + "-" + (m[2] ? m[2].toUpperCase() + "-" : "") + (m[3] ? "AP" + m[4].padStart(2, "0") : m[4].padStart(3, "0")) : "";
}
// how many stars a rarity has: "SR★★" -> 2
export const starsOf = rarity => (String(rarity || "").match(/★/g) || []).length;

// ---------- names ----------
// TCGplayer's names carry what tells a card's printings apart, "Toshiro Hitsugaya (085) (SR**)", "Reze (Release Event
// Winner)": shown without it (cleanName), and what it is said on its own (versionOf: "Release Event Winner"). What's
// part of the card's own name stays: "Eren Jaeger (Attack Titan)", and what an Action Point card pictures.
const PLACE = /^(?:AP|P-)?\d{1,3}\*?$|^\d-(?:AP)?\d{1,3}$|^(?:Pc)?(?:C|U|R|SR|UR|SP|AP)[*★]{0,3}$|^AP\d+[*★]*$/i;
const VERSION = /\b(box topper|foil|winner|judge|serial|gold|silver|regionals?|release event|finals|place|promotion|promo|pack|expo|fest|festival|participa\w+|championship|comic con|anime nyc|gen con|round1|\d{2}-\d{2}|top \d+|event|store|tournament|stamped|signed)\b/i;
const partsOf = name => [...String(name || "").matchAll(/\(([^()]*)\)/g)].map(m => m[1].trim());
export const cleanName = name => String(name || "").replace(/\s*\(([^()]*)\)/g, (all, t) => PLACE.test(t.trim()) || VERSION.test(t) ? "" : all).replace(/\s+-\s+Release Event$/i, "").replace(/\s{2,}/g, " ").trim();
export function versionOf(name) {
  const out = partsOf(name).filter(t => t && !PLACE.test(t) && VERSION.test(t)).map(t => /^judge$/i.test(t) ? "Judge" : t);
  if (/\s+-\s+Release Event$/i.test(String(name || ""))) out.push("Release Event");
  return out.join(" · ");
}
