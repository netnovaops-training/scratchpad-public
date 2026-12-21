/* captain_bake_gen.js - Node side of captain_bake.py (2026-12-09, Captain go-live on /home).
   Usage: node captain_bake_gen.js <path to captain-gen.js>  < JSON list of card options on stdin.
   Prints the generator result for each (key, still SVG, sizes, style): the SAME captain-gen.js the page loads
   (wall/captain/captain-gen.js), so baked keys always match what the browser asks for. */
const G = require(require("path").resolve(process.argv[2]));
let raw = "";
process.stdin.on("data", (d) => (raw += d));
process.stdin.on("end", () => process.stdout.write(JSON.stringify(JSON.parse(raw).map((o) => {
  const c = G.card(o); return { key: c.key, still: c.still, W: c.W, pad: c.pad, style: c.style, title: o.title };
}))));
