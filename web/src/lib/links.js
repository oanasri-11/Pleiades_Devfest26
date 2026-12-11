import { byId } from "../data/screens.js";

const SAMPLE = { id: "demo", ref: "bt-alg" };

// Concrete URL for a screen id (the design's screen inventory). Param segments get a synthetic sample value.
export function href(id) {
  const s = byId[id];
  if (!s) return "/";
  return s.rt.replace(/:(\w+)/g, (_, k) => SAMPLE[k] || "demo");
}

// "text|tone" cell strings from the inventory: tone is a status color or "ltr".
export function parseCell(v) {
  const [text, tag] = String(v).split("|");
  if (tag === "ltr") return { text, tone: "", dir: "ltr" };
  return { text, tone: tag || "", dir: "auto" };
}

// Concrete URL for a screen whose route has a parameter, using the real record id.
export function hrefId(id, param) {
  const s = byId[id];
  return s ? s.rt.replace(/:(\w+)/, param) : "/";
}
