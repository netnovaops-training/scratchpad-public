/* bake-gen.js - Node side of bake.py (2026-12-09): reads a JSON list of card options on stdin, prints the
   captain-gen.js result for each (key, clip vars, tilt, still SVG, flick SVG). One generator for page and baker. */
const G = require("./captain-gen.js");
let raw = "";
process.stdin.on("data", (d) => (raw += d));
process.stdin.on("end", () => process.stdout.write(JSON.stringify(JSON.parse(raw).map((o) => G.card(o)))));
