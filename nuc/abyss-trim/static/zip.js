// Abyss zip (T1016, 2026-11-24): a minimal, self-contained .zip writer and reader, no CDN, no library.
// Why: a Shareable link carries ONE file. With several files picked, the SENDER's browser packs them into one .zip
// HERE, before encryption (send.js), so the server only ever sees one ciphertext and no file names. The recipient's
// page (sview.js) decrypts it and lists the files inside from the zip itself (central directory), with a per-file
// Download (a slice of the decrypted zip, byte-identical) and an inline preview.
// Format: STORED entries only (method 0, no compression: photos, videos and PDFs are already compressed), UTF-8
// names (flag bit 11), CRC-32, classic zip32 (Abyss caps a file at 200 MB, far under 4 GB and 65535 entries).
// The reader accepts ONLY what this writer makes (stored, not encrypted, sizes that fit the buffer); anything else
// answers null and the page offers just the whole .zip. Its SHA-256 is pinned in test_abyss.py (test_zip_js_pinned):
// change this file on purpose, then update the pin.
// Verified 2026-11-24: test_t1016_pw.py zips 2 files in the browser, the link opens, the list shows both, each
// per-file download and the whole .zip's members are byte-identical to the originals (Python zipfile reads it).
"use strict";
(function (root) {
  const CRC = (() => { const t = new Uint32Array(256); for (let i = 0; i < 256; i++) { let c = i;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[i] = c >>> 0; } return t; })();
  function crc32(u) { let c = 0xFFFFFFFF; for (let i = 0; i < u.length; i++) c = CRC[(c ^ u[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }
  const enc = new TextEncoder(), dec = new TextDecoder();
  // A name safe inside a zip and on any disk: no folders, no control or reserved characters, never empty.
  function cleanName(n) {
    const s = String(n || "").replace(/[\\/:*?"<>|\x00-\x1f]/g, "_").replace(/^\.+/, "_").trim().slice(0, 200);
    return s || "file";
  }
  // Same name twice: "a.jpg", "a (2).jpg", "a (3).jpg".
  function uniqueNames(names) {
    const seen = new Set();
    return names.map(n => {
      let name = cleanName(n), i = 2;
      const dot = name.lastIndexOf("."), stem = dot > 0 ? name.slice(0, dot) : name, ext = dot > 0 ? name.slice(dot) : "";
      while (seen.has(name.toLowerCase())) name = stem + " (" + i++ + ")" + ext;
      seen.add(name.toLowerCase());
      return name;
    });
  }
  function dosTime(ms) {
    const d = new Date(ms || Date.now()), y = Math.max(1980, d.getFullYear());
    return {time: (d.getHours() << 11) | (d.getMinutes() << 5) | (d.getSeconds() >> 1),
            date: ((y - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate()};
  }
  // files: File or Blob objects (a Blob may carry .name). Answers a Blob of type application/zip.
  async function make(files) {
    const names = uniqueNames(files.map(f => f.name)), parts = [], cen = [];
    let off = 0;
    for (let i = 0; i < files.length; i++) {
      const data = new Uint8Array(await files[i].arrayBuffer()), nm = enc.encode(names[i]);
      const crc = crc32(data), size = data.length, t = dosTime(files[i].lastModified);
      const loc = new DataView(new ArrayBuffer(30));
      loc.setUint32(0, 0x04034b50, true); loc.setUint16(4, 20, true); loc.setUint16(6, 0x0800, true);
      loc.setUint16(10, t.time, true); loc.setUint16(12, t.date, true); loc.setUint32(14, crc, true);
      loc.setUint32(18, size, true); loc.setUint32(22, size, true); loc.setUint16(26, nm.length, true);
      const c = new DataView(new ArrayBuffer(46));
      c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint16(8, 0x0800, true);
      c.setUint16(12, t.time, true); c.setUint16(14, t.date, true); c.setUint32(16, crc, true);
      c.setUint32(20, size, true); c.setUint32(24, size, true); c.setUint16(28, nm.length, true); c.setUint32(42, off, true);
      parts.push(loc.buffer, nm, data); cen.push(c.buffer, nm);
      off += 30 + nm.length + size;
    }
    const cdLen = cen.reduce((n, p) => n + p.byteLength, 0), end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true); end.setUint16(8, files.length, true); end.setUint16(10, files.length, true);
    end.setUint32(12, cdLen, true); end.setUint32(16, off, true);
    return new Blob(parts.concat(cen, [end.buffer]), {type: "application/zip"});
  }
  // u: the whole zip as a Uint8Array. Answers [{name, size, start, crc}] (start = byte offset of the file's data in u)
  // or null when it isn't a zip this writer made.
  function list(u) {
    if (!(u instanceof Uint8Array) || u.length < 22) return null;
    const v = new DataView(u.buffer, u.byteOffset, u.length);
    let e = -1;
    for (let i = u.length - 22; i >= Math.max(0, u.length - 22 - 65535); i--) if (v.getUint32(i, true) === 0x06054b50) { e = i; break; }
    if (e < 0) return null;
    const count = v.getUint16(e + 10, true), cdLen = v.getUint32(e + 12, true), cdOff = v.getUint32(e + 16, true);
    if (cdOff + cdLen > e || count > 65535) return null;
    const out = [];
    let p = cdOff;
    for (let n = 0; n < count; n++) {
      if (p + 46 > e || v.getUint32(p, true) !== 0x02014b50) return null;
      const flags = v.getUint16(p + 8, true), method = v.getUint16(p + 10, true), crc = v.getUint32(p + 16, true);
      const csize = v.getUint32(p + 20, true), size = v.getUint32(p + 24, true);
      const nl = v.getUint16(p + 28, true), xl = v.getUint16(p + 30, true), cl = v.getUint16(p + 32, true), lo = v.getUint32(p + 42, true);
      if (method !== 0 || (flags & 1) || csize !== size || p + 46 + nl > e) return null;
      const name = dec.decode(u.subarray(p + 46, p + 46 + nl));
      if (lo + 30 > cdOff || v.getUint32(lo, true) !== 0x04034b50) return null;
      const start = lo + 30 + v.getUint16(lo + 26, true) + v.getUint16(lo + 28, true);
      if (start + size > cdOff) return null;
      if (!name.endsWith("/")) out.push({name: cleanName(name.split("/").pop()), size, start, crc});
      p += 46 + nl + xl + cl;
    }
    return out;
  }
  root.AbyssZip = {make, list, crc32, cleanName, uniqueNames};
})(typeof self !== "undefined" ? self : this);
