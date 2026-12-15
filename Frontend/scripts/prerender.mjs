// After `vite build`: put the home page's HTML (Hebrew, logged out) into dist/index.html,
// so search engines and link previews see its text without running JavaScript.
import { readFile, writeFile } from "node:fs/promises";
import { createServer } from "vite";

const SITE = "https://www.novachat.co.il";
const PLACE = "<!--prerendered-->";
const file = new URL("../dist/index.html", import.meta.url);

const vite = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: "custom", mode: "production" });
try {
  const { renderHome } = await vite.ssrLoadModule("/src/prerender.jsx");

  // The little of the browser that the home page reads while rendering: a new visitor, nothing saved
  const define = (name, value) => Object.defineProperty(globalThis, name, { value, configurable: true });
  define("localStorage", { getItem: () => null });
  define("document", { documentElement: { dataset: {} } });
  // "Reduced motion": the example chat is written out in full instead of being played
  define("window", { location: { origin: SITE }, matchMedia: () => ({ matches: true }) });

  const home = renderHome();
  const page = await readFile(file, "utf8");
  if (!page.includes(PLACE) || !home.includes("<h1>")) throw new Error("prerender: nothing to insert, or no place for it");
  await writeFile(file, page.replace(PLACE, () => home));
  console.log(`prerendered the home page: ${Math.round(home.length / 1024)} kB`);
} finally {
  await vite.close();
}
