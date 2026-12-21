/* Space-junk pixel generators for /home (extracted from wall/home.js rocks module, 2026-12-09). Used only by bake.py,
   which runs them in the real page (so theme colours resolve) and paints the cells into small WebP files. */
window.JunkGen = (() => {
    const NS = "http://www.w3.org/2000/svg", NEON = ["#3ff0ff", "#ff4fd8", "#b6ff3b", "#ffb52e"];
    let uid = 0;
    const mk = (tag, attrs) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); return e; };
    function rng(seed) { let s = seed || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
    /* 12-09 later, Jason: "space junk like satellites and more realistic rocks ... even if cartoony as if pixelated,
       like making dots appear over the cards too". Pixel rocks: a 13-17 cell grid, each cell inside a lumpy outline
       shaded from the top left (4 tones from the theme ink + an outline), craters as darker cells with a lit rim
       cell. Satellites: a small pixel map (panels, struts, body, dish), dark colours, no glow (home-theme-spec).
       Specks: one element per layer, its dots are box-shadows (one paint, then only moved). All drawn with
       shape-rendering crispEdges, so they stay square at any size. */
    function pixels(w, h, cells) {   // cells: [x, y, colour]; one rect per cell
      const svg = mk("svg", { viewBox: `0 0 ${w} ${h}`, "aria-hidden": "true", focusable: "false", "shape-rendering": "crispEdges" });
      for (const [x, y, c] of cells) { const q = mk("rect", { x, y, width: 1, height: 1 }); q.style.fill = c; svg.append(q); }
      return svg;
    }
    function pixelRock(r) {
      const n = 13 + Math.floor(r() * 5), c = (n - 1) / 2, R = n * .44;
      const lobes = Array.from({ length: 7 }, () => .78 + r() * .3), ph = r() * 6.3;
      const rad = (a) => { const t = ((a + ph) / (Math.PI * 2)) * 7, i = Math.floor(t), f = t - i;
        return R * (lobes[i % 7] * (1 - f) + lobes[(i + 1) % 7] * f); };
      const inside = (x, y) => Math.hypot(x - c, (y - c) * 1.12) <= rad(Math.atan2(y - c, x - c));
      const T = ["color-mix(in oklab, var(--ink-2) 80%, var(--surface-2))", "color-mix(in oklab, var(--ink-3) 70%, var(--surface-2))",
                 "color-mix(in oklab, var(--ink-3) 40%, var(--surface-2))", "color-mix(in oklab, var(--bg) 55%, var(--surface-2))"];
      const edge = "color-mix(in oklab, var(--bg) 80%, var(--line))";
      const craters = Array.from({ length: 1 + Math.floor(r() * 3) }, () => [c - 3 + r() * 6, c - 3 + r() * 6, .9 + r() * 1.4]);
      const cells = [];
      for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
        if (!inside(x, y)) continue;
        const rim = !inside(x - 1, y) || !inside(x + 1, y) || !inside(x, y - 1) || !inside(x, y + 1);
        const lit = ((c - x) * .7 + (c - y) * .7) / R + (r() - .5) * .35;   // light from the top left, a little grain
        let t = lit > .45 ? 0 : lit > 0 ? 1 : lit > -.45 ? 2 : 3;
        for (const [cx, cy, cr] of craters) { const d = Math.hypot(x - cx, y - cy);
          if (d < cr) t = 3; else if (d < cr + 1 && y > cy) t = Math.max(0, t - 1); }
        cells.push([x, y, rim && lit < .2 ? edge : T[t]]);
      }
      return pixels(n, n, cells);
    }
    const SAT = ["..........a.........", "..........a.........", "PPPPPP...dDDd...PPPPP", "PgPgPP--.DddD.--PgPgP",
                 "PPPPPP...DddD...PPPPP", "PgPgPP--.DddD.--PgPgP", "PPPPPP...dDDd...PPPPP", "..........w.........", ".........w.w........"];
    function satellite(r) {
      const K = { P: "#1d3157", g: "#0f1a30", "-": "#59606e", D: r() < .5 ? "#a8894a" : "#8c95a6", d: "#4b4f5a", a: "#6d7380", w: "#7d8494" };
      const cells = [];
      SAT.forEach((row, y) => [...row].forEach((ch, x) => { if (K[ch]) cells.push([x, y, K[ch]]); }));
      return pixels(21, SAT.length, cells);
    }
    function specks(r, n, size) {   // dots over the cards: one element, box-shadow dots, twice across so the loop is seamless
      const sp = document.createElement("span"); sp.className = "specks";
      const dots = [];
      for (let i = 0; i < n; i++) {
        const x = (r() * 100).toFixed(1), y = (r() * 100).toFixed(1), a = (.35 + r() * .45).toFixed(2);
        const col = `color-mix(in oklab, var(--ink-2) ${Math.round(a * 100)}%, transparent)`;
        dots.push(`${x}vw ${y}vh 0 0 ${col}`, `${(+x + 100).toFixed(1)}vw ${y}vh 0 0 ${col}`);
      }
      sp.style.setProperty("--px", size + "px"); sp.style.boxShadow = dots.join(", ");
      return sp;
    }
    /* 12-09 later still, Jason: "more simulated planets and styles like lava and ice ... and cube planets that are also
       pixel". Each planet is a lit sphere on a pixel grid: light from the top left gives 4 tones, a value-noise map
       picks the surface (crust vs lava cracks, ice vs crevasses, sea vs land + cloud, gas bands + a storm). Lava stays
       bright on the night side (it makes its own light); still no CSS glow. One ringed gas giant; its ring passes behind then in front. */
    function noise(r, g) {   // value noise on a g x g grid, sampled in 0..1 coords, returns 0..1
      const v = Array.from({ length: (g + 1) * (g + 1) }, () => r());
      return (x, y) => { x = Math.max(0, Math.min(.999, x)) * g; y = Math.max(0, Math.min(.999, y)) * g;
        const i = Math.floor(x), j = Math.floor(y), fx = x - i, fy = y - j, at = (a, b) => v[b * (g + 1) + a];
        const top = at(i, j) * (1 - fx) + at(i + 1, j) * fx, bot = at(i, j + 1) * (1 - fx) + at(i + 1, j + 1) * fx;
        return top * (1 - fy) + bot * fy; };
    }
    const PLANET = {
      lava:  { a: ["#5a3a33", "#3d2622", "#2a1916", "#170d0c"], b: ["#ffd36b", "#ff8a2a", "#d4471c", "#a3341a"] },
      ice:   { a: ["#f4fbff", "#cfe6f2", "#94b8cf", "#4d6a85"], b: ["#9fd2ec", "#6eaed3", "#4a86ad", "#2b4f6e"] },
      sea:   { a: ["#5fa8e8", "#2f74c0", "#1d4f8f", "#0e2a52"], b: ["#8fcf6a", "#5a9e45", "#3b6e30", "#1f3a1c"], c: ["#ffffff", "#e3ecf5", "#aab8c8", "#5a6678"] },
      gas:   { a: ["#f2d9a8", "#d9b27a", "#a8804f", "#5e4430"], b: ["#e89a5a", "#c2703a", "#8c4b26", "#4d2915"], c: ["#fff1d6", "#eedcb8", "#bba57f", "#6b5a42"] },
    };
    function pixelPlanet(r, kind) {
      const n = 20 + Math.floor(r() * 5), ring = kind === "gas", W = ring ? Math.round(n * 1.7) : n;
      const cx = (W - 1) / 2, cy = (n - 1) / 2, R = n * .36, P = PLANET[kind];
      const n1 = noise(r, 5), n2 = noise(r, 9), storm = [cx + (r() - .5) * R, cy + R * .35];
      const L = [-.55, -.55, .63], cells = [], onPlanet = new Set();
      const tone = (lum) => lum > .72 ? 0 : lum > .38 ? 1 : lum > .08 ? 2 : 3;
      for (let y = 0; y < n; y++) for (let x = 0; x < W; x++) {
        const dx = (x - cx) / R, dy = (y - cy) / R, d2 = dx * dx + dy * dy;
        if (d2 > 1) continue;
        onPlanet.add(x + "," + y);
        const z = Math.sqrt(1 - d2), t = tone(dx * L[0] + dy * L[1] + z * L[2]);
        const u = (dx + 1) / 2, v = (dy + 1) / 2, a = n1(u, v), b = n2(u, v);
        let col = P.a[t];
        if (kind === "lava") { if (Math.abs(a - .5) < .07 || b > .78) col = P.b[Math.min(t, 2)]; }   // cracks and pools glow on the dark side too
        else if (kind === "ice") { if (Math.abs(b - .5) < .045) col = P.b[t]; if (Math.abs(dy) > .78) col = P.a[Math.max(0, t - 1)]; }   // crevasses, white poles
        else if (kind === "sea") { if (a > .56) col = P.b[t]; if (b > .66) col = P.c[t]; }   // land, then cloud over it
        else if (kind === "gas") { const band = Math.floor((dy * 3.2 + a * .9 + 4) % 3); col = [P.a, P.b, P.c][band][t];
          if (Math.hypot((x - storm[0]) / 1.6, y - storm[1]) < 1.3) col = "#b8452e"; }
        cells.push([x, y, col]);
      }
      if (ring) {   // a flat ellipse: hidden behind the planet's top half, drawn over its bottom half
        const ra = W * .48, rb = n * .14, ringCells = [];
        for (let y = 0; y < n; y++) for (let x = 0; x < W; x++) {
          const e = ((x - cx) / ra) ** 2 + ((y - cy) / rb) ** 2;
          if (e > 1 || e < .52) continue;
          const behind = y < cy && onPlanet.has(x + "," + y);
          if (behind) continue;
          ringCells.push([x, y, e > .82 ? "#8a7450" : e > .66 ? "#d9c79a" : "#b39a6b"]);
        }
        cells.push(...ringCells);
      }
      return pixels(W, n, cells);
    }
    /* Jason after the first preview: "An x planet and cuboid humanoid planet, not a Minecraft planet" (answers: X-shaped;
       humanoid). xPlanet: two crossed rock bars, each shaded like a lit cylinder, rough edges and craters from noise.
       blockGiant: a planet built as a blocky giant (head, body, arms, legs); every block shows a front face, a lit top
       and a dark right side. Purple strata rock, a sea-and-land map on its top faces and chest, two lamp eyes.
       Kept clear of any game character's look: no skin tones, no shirt and trousers, a stone titan instead. */
    function xPlanet(r) {
      const n = 23, c = (n - 1) / 2, L = [-.55, -.55, .63], nz = noise(r, 6), cells = [];
      const rock = ["#d9a6b8", "#a86f88", "#744760", "#43263a"], pit = "#2a1420";
      const bars = [[.7071, .7071], [.7071, -.7071]];
      for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
        const dx = x - c, dy = y - c, a = nz(x / n, y / n); let best = -2;
        for (const [ax, ay] of bars) {
          const along = dx * ax + dy * ay, px = -ay, py = ax, perp = dx * px + dy * py;
          const half = 3.1 + (a - .5) * 1.6, reach = 10.6 + (a - .5) * 1.5;
          if (Math.abs(perp) > half || Math.abs(along) > reach) continue;
          const s = perp / half, z = Math.sqrt(Math.max(0, 1 - s * s));
          best = Math.max(best, (px * s) * L[0] + (py * s) * L[1] + z * L[2]);
        }
        if (best < -1) continue;
        const t = best > .62 ? 0 : best > .36 ? 1 : best > .1 ? 2 : 3;
        cells.push([x, y, nz((x * 3 % n) / n, (y * 3 % n) / n) > .8 ? pit : rock[t]]);
      }
      return pixels(n, n, cells);
    }
    /* Jason: "The humanoid needs work". Redrawn 2026-12-09: a stone titan on a 30 x 36 grid. Every block has a front
       face shaded top to bottom with a lit left edge, a pale top face and a dark right side (light from the top left);
       shoulders, hands, a belt and feet; a dark visor with two lamp eyes; a framed little world (sea, land, a glint)
       set in the chest as its core; seams on the body; a 1 px dark outline round the whole figure. Stone colours only. */
    function blockGiant(r) {
      const W = 30, H = 36, D = 2, grid = Array.from({ length: H }, () => Array(W).fill(null)), nz = noise(r, 6);
      const set = (x, y, c) => { if (x >= 0 && y >= 0 && x < W && y < H) grid[y][x] = c; };
      const STONES = [   // per variant: lilac, sandstone, slate, moss; [front 4 tones, top, side 2]
        [["#b0a8c8", "#9a91b4", "#837a9e", "#6b6388"], "#c9c2e0", ["#4f4868", "#403a58"]],
        [["#d2b48c", "#bf9f76", "#a3845e", "#86694a"], "#e6cfaa", ["#5e4a36", "#4a3a2a"]],
        [["#8fa3b8", "#7a8ea4", "#65788e", "#506275"], "#aabdd0", ["#3a4858", "#2e3a48"]],
        [["#9fb09a", "#8a9c85", "#73856e", "#5d6e59"], "#bacbb4", ["#3f4c3c", "#323d30"]]];
      const [stone, topc, side] = STONES[Math.floor(r() * STONES.length)], wave = r() < .5, crest = r() < .45;
      const metal = ["#4a4460", "#3a3550"], eye = r() < .5 ? "#ffe27a" : "#7fd6e8";
      const block = (x0, y0, w, h, pal = stone) => {
        for (let k = 1; k <= D; k++) for (let x = x0 + k; x < x0 + w + k; x++) set(x, y0 - k, topc);
        for (let k = 1; k <= D; k++) for (let y = y0 - k + 1; y < y0 + h - k + 1; y++) set(x0 + w - 1 + k, y, side[k - 1]);
        for (let y = y0; y < y0 + h; y++) for (let x = x0; x < x0 + w; x++)
          set(x, y, x === x0 ? pal[0] : pal[Math.min(pal.length - 1, 1 + Math.floor((y - y0) / Math.max(1, h / (pal.length - 1))))]);
      };
      block(9, 25, 5, 7); block(16, 25, 5, 7);               // legs
      block(8, 31, 6, 3, metal); block(16, 31, 6, 3, metal); // feet
      block(4, 15, 3, 8); block(4, 23, 3, 2, metal);         // left arm and hand
      if (wave) { block(23, 4, 3, 7); block(23, 2, 3, 2, metal); }   // right arm raised, waving
      else { block(23, 15, 3, 8); block(23, 23, 3, 2, metal); }
      block(8, 22, 14, 3, metal);                            // belt
      block(7, 12, 16, 10);                                  // body
      block(3, 11, 5, 4); block(22, 11, 5, 4);               // shoulders
      block(13, 10, 4, 2, metal);                            // neck
      block(10, 2, 10, 8);                                   // head
      if (crest) [[12, 1], [13, 0], [14, 1], [15, 0], [16, 1], [17, 1]].forEach(([x, y]) => { set(x, y, "#7fd6e8"); set(x, y + 1, "#4aa8c0"); });   // crystal crest
      for (let x = 11; x < 19; x++) set(x, 5, "#1e1a2c"), set(x, 6, "#1e1a2c");   // visor
      set(12, 5, eye); set(13, 5, eye); set(16, 5, eye); set(17, 5, eye); set(12, 6, "#8a7a40"); set(16, 6, "#8a7a40");
      for (let x = 12; x < 18; x++) set(x, 8, metal[1]);                          // mouth grille
      for (let y = 13; y < 22; y++) if (y < 14 || y > 19) set(15, y, stone[3]);  // seam above and below the core
      set(9, 21, stone[3]); set(20, 21, stone[3]);
      const CORES = [   // Jason: "Humanoid has different color planets": [surface lit, surface dark, sea lit, sea dark]
        ["#b9e08a", "#6fa850", "#7fc4f0", "#3f7ac4"],   // earth
        ["#ffd36b", "#ff8a2a", "#5a3a33", "#2a1916"],   // lava
        ["#f4fbff", "#cfe6f2", "#9fd2ec", "#4a86ad"],   // ice
        ["#f2d9a8", "#c2703a", "#e89a5a", "#8c4b26"],   // gas
        ["#ff8ad8", "#c04aa0", "#7fe0d0", "#2f8a80"],   // alien
        ["#e0b0ff", "#9a5ad8", "#3a2a6a", "#1e1440"]];  // violet
      const core = CORES[Math.floor(r() * CORES.length)];
      const cx = 15, cy = 17, R = 3.2;                                            // the chest core: a framed little world
      for (let y = 12; y < 23; y++) for (let x = 10; x < 21; x++) {
        const d = Math.hypot(x - cx, y - cy);
        if (d < R) {
          const a = nz((x - cx + R) / (2 * R), (y - cy + R) / (2 * R)), lit = (cx - x) + (cy - y) > 1.5;
          set(x, y, a > .55 ? (lit ? core[0] : core[1]) : (lit ? core[2] : core[3]));
        } else if (d < R + 1.1) set(x, y, metal[0]);
      }
      set(cx - 1, cy - 2, "#ffffff");                                             // glint
      const cells = [];
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        if (grid[y][x]) { cells.push([x, y, grid[y][x]]); continue; }
        const near = [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([dx, dy]) => grid[y + dy] && grid[y + dy][x + dx]);
        if (near) cells.push([x, y, "#14111f"]);                                   // outline
      }
      return pixels(W, H, cells);
    }
    /* Jason: "And what about suns of diff colors". Pixel star on a 27 x 27 grid: a disc brightest in the middle and
       darker to the edge (limb darkening), grainy surface from noise, a few dark spots on the cooler stars, and a ragged
       corona of rays (angle noise decides each ray's length) in fading see-through pixels. No CSS glow. Types: yellow,
       orange dwarf, red giant, blue giant, white dwarf (smaller disc). */
    const SUNS = {
      yellow: [["#fffbe0", "#ffe680", "#ffc93a", "#f0a020"], [255, 210, 90], 7.2, true],
      orange: [["#ffe8c0", "#ffb060", "#ff8a2a", "#d45a10"], [255, 150, 60], 6.4, true],
      red:    [["#ffc0a0", "#ff7a50", "#e04a2a", "#a02818"], [255, 90, 60], 8.6, true],
      blue:   [["#f4fbff", "#c0e4ff", "#80bcff", "#4a86e0"], [140, 200, 255], 7.8, false],
      white:  [["#ffffff", "#f0f4ff", "#d8e2f4", "#b0bed8"], [220, 230, 255], 4.8, false],
    };
    function sun(r, type) {
      const W = 27, c = 13, [tones, glow, R, spots] = SUNS[type], cells = [], grain = noise(r, 8), rays = noise(r, 12);
      const spot = spots ? Array.from({ length: 1 + Math.floor(r() * 3) }, () => [c + (r() - .5) * R, c + (r() - .5) * R, .8 + r() * .9]) : [];
      for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) {
        const d = Math.hypot(x - c, y - c);
        if (d <= R) {
          const t = d / R + (grain(x / W, y / W) - .5) * .35, i = t < .35 ? 0 : t < .65 ? 1 : t < .9 ? 2 : 3;
          const dark = spot.some(([sx, sy, sr]) => Math.hypot(x - sx, y - sy) < sr);
          cells.push([x, y, dark ? tones[3] : tones[i]]);
        } else {
          const a = Math.atan2(y - c, x - c), len = 1.2 + rays((a + Math.PI) / (2 * Math.PI), .5) * 4.5;
          if (d - R <= len) { const f = 1 - (d - R) / (len + .5);
            cells.push([x, y, `rgba(${glow[0]},${glow[1]},${glow[2]},${(.15 + f * .55).toFixed(2)})`]); }
        }
      }
      return pixels(W, W, cells);
    }
    /* Jason: "The cube just has to have advanced cities on top with a dome". An isometric rock block (strata down the
       sides, left side lit) with a metal plaza on top, pixel towers with lit windows and a spire, all under a glass
       dome: a faint tint inside, a pale rim and a white glint at the top left. 25 x 30 grid. */
    function cubeCity(r) {
      const W = 25, H = 30, cells = [], nz = noise(r, 5);
      const poly = (p, x, y) => { let inn = false;
        for (let i = 0, j = p.length - 1; i < p.length; j = i++) { const [xi, yi] = p[i], [xj, yj] = p[j];
          if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) inn = !inn; } return inn; };
      const T = [12.5, 12], Lf = [2, 17.5], Rt = [23, 17.5], F = [12.5, 23], BL = [2, 24.5], BR = [23, 24.5], B = [12.5, 30];
      const top = [T, Rt, F, Lf], left = [Lf, F, B, BL], right = [F, Rt, BR, B];
      const strataL = ["#8f86a8", "#766d91", "#5f5878", "#4a4460"], strataR = ["#5f5878", "#4a4460", "#3a3550", "#2c2840"];
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        const px = x + .5, py = y + .5;
        if (poly(top, px, py)) { cells.push([x, y, (x + y) % 4 === 0 ? "#4f4868" : "#3a3550"]); continue; }   // plaza with a grid
        const side = poly(left, px, py) ? "L" : poly(right, px, py) ? "R" : "";
        if (!side) continue;
        const edge = side === "L" ? 17.5 + (px - 2) * .524 : 23 - (px - 12.5) * .524, layer = Math.min(3, Math.floor((py - edge) / 1.8));
        const S = side === "L" ? strataL : strataR;
        cells.push([x, y, layer > 0 && (x * 7 + y * 3) % 11 === 0 && nz(x / W, y / H) > .6 ? "#7fd6e8" : S[layer]]);
      }
      const spots = [];
      for (let y = 14; y <= 21; y += 2) for (let x = 5; x <= 19; x += 3) if (poly(top, x + .5, y + .5) && poly(top, x + 1.5, y + .5) && r() < .6) spots.push([x + (y % 4 ? 1 : 0), y]);
      spots.sort((a, b) => a[1] - b[1]);   // back rows first, so near towers overlap far ones
      for (const [bx, by] of spots) {
        const mid = 1 - Math.min(1, Math.hypot(bx - 12.5, (by - 17.5) * 2) / 11), h = 2 + Math.round(mid * 6 + r() * 2);
        for (let k = 0; k < h; k++) {
          const y = by - k, lit = k % 2 === 1 && r() < .35;
          cells.push([bx, y, lit ? "#ffe27a" : "#c9c3e0"], [bx + 1, y, lit && r() < .5 ? "#7fd6e8" : "#7d7699"]);
        }
        if (h >= 8) cells.push([bx, by - h, "#c9c3e0"], [bx, by - h - 1, "#ff6b6b"]);   // spire with a light
      }
      const cx = 12.5, cy = 17.5, rx = 10, ryUp = 12;   // dome: a half ellipse standing on the plaza; below that only a tint on the plaza
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        const below = y + .5 >= cy, dx = (x + .5 - cx) / rx, dy = (y + .5 - cy) / ryUp, e = dx * dx + dy * dy;
        if (below) { if (poly([[cx - rx, cy], [cx, cy + rx * .524], [cx + rx, cy]], x + .5, y + .5)) cells.push([x, y, "rgba(150,210,255,.12)"]); continue; }
        if (e > 1) continue;
        if (e > .84) cells.push([x, y, "rgba(190,235,255,.6)"]);
        else if (y + .5 < cy && dx < -.35 && dy < -.45 && e > .6) cells.push([x, y, "rgba(255,255,255,.75)"]);
        else cells.push([x, y, "rgba(150,210,255,.12)"]);
      }
      return pixels(W, H, cells);
    }
    /* Jason: "Maybe a black hole". Pixel black hole, 33 x 21, drawn back to front: the lensed far side of the disk
       bent up over the top, the back half of the flat disk, the black shadow, a thin bright photon ring, then the
       front half of the disk across the shadow. The disk runs white-hot inside to deep red outside and is brighter on
       the left (the side turning toward us). */
    function blackHole(r) {
      const W = 33, H = 21, cx = 16, cy = 10, cells = [], nz = noise(r, 7);
      const hot = ["#fff6dc", "#ffd36b", "#ff9a3a", "#d4561c", "#7a2410"];
      const heat = (t, x) => hot[Math.min(4, Math.max(0, Math.floor(t * 5 + (x > cx ? .8 : 0) + (nz(x / W, t) - .5) * .8)))];
      const disk = (front) => { for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        const dx = (x - cx) / 15.5, dy = (y - cy) / 3.2, e = Math.sqrt(dx * dx + dy * dy);
        if (e > 1 || e < .36 || (y >= cy) !== front) continue;
        cells.push([x, y, heat((e - .36) / .64, x)]);
      } };
      for (let y = 0; y < cy; y++) for (let x = 0; x < W; x++) {   // lensed far side: an arch over the hole
        const d = Math.hypot(x - cx, (y - cy) * 1.05);
        if (d >= 6.2 && d <= 8.6) cells.push([x, y, heat((d - 6.2) / 2.4, x)]);
      }
      disk(false);
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        const d = Math.hypot(x - cx, y - cy);
        if (d < 5) cells.push([x, y, "#000000"]); else if (d < 6.1) cells.push([x, y, d < 5.6 ? "#fff6dc" : "#ffd36b"]);
      }
      disk(true);
      return pixels(W, H, cells);
    }
  return { rng, sun, pixelRock, satellite, pixelPlanet, xPlanet, blockGiant, cubeCity, blackHole };
})();
