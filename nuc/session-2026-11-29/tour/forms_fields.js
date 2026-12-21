#!/usr/bin/env node
// forms_fields.js IN.pdf OUT.json -- list a PDF form's fillable fields for the tour Forms page (T1107, 2026-11-29).
// For each field: name, type (text/check/radio/select), label (the PDF's own tooltip /TU when it has one, else a
// cleaned-up field name), page number, max length, and the choices for radio/select fields. The page builds its
// HTML form from this list and fills the same PDF with pdf-lib in the visitor's browser; nothing is sent anywhere.
// A PDF with no AcroForm fields (or an XFA-only form) gives fields: [] and the page offers print-blank instead.
global.self = global;
const fs = require("fs");
const {PDFDocument, PDFName, PDFTextField, PDFCheckBox, PDFRadioGroup, PDFDropdown, PDFOptionList} = require("./shared/pdf-lib.min.js");

(async () => {
  const [inp, out] = process.argv.slice(2);
  const pdf = await PDFDocument.load(fs.readFileSync(inp), {ignoreEncryption: true});
  const pages = pdf.getPages().map(p => p.ref.toString());
  let form, fields = [];
  try { form = pdf.getForm(); fields = form.getFields(); } catch { fields = []; }
  const label = f => {
    const tu = f.acroField.dict.get(PDFName.of("TU"));
    const t = tu ? (tu.decodeText ? tu.decodeText() : String(tu)) : "";
    return (t || f.getName().replace(/[._\[\]0-9]+/g, " ").replace(/([a-z])([A-Z])/g, "$1 $2")).replace(/\s+/g, " ").trim();
  };
  const pageOf = f => {
    const w = f.acroField.getWidgets()[0];
    const p = w && w.P && w.P();
    const i = p ? pages.indexOf(p.toString()) : -1;
    if (i >= 0) return i + 1;
    // widgets without /P: find the page whose /Annots holds this widget
    const ref = f.acroField.getWidgets().length ? pdf.context.getObjectRef(w.dict) : null;
    if (ref) for (const [n, pg] of pdf.getPages().entries()) {
      const an = pg.node.Annots(); if (an && an.asArray().some(a => a.toString() === ref.toString())) return n + 1;
    }
    return 0;
  };
  const list = fields.map(f => {
    const base = {name: f.getName(), label: label(f), page: pageOf(f)};
    if (f instanceof PDFTextField) return {...base, type: "text", max: f.getMaxLength() || 0, multi: f.isMultiline()};
    if (f instanceof PDFCheckBox) return {...base, type: "check"};
    if (f instanceof PDFRadioGroup) return {...base, type: "radio", options: f.getOptions()};
    if (f instanceof PDFDropdown || f instanceof PDFOptionList) return {...base, type: "select", options: f.getOptions()};
    return {...base, type: "other"};
  }).filter(f => f.type !== "other");
  const xfa = !!pdf.catalog.lookup(PDFName.of("AcroForm"))?.lookup?.(PDFName.of("XFA"));
  fs.writeFileSync(out, JSON.stringify({pages: pages.length, xfa, fields: list}));
  console.log(`${inp}: ${pages.length} pages, ${list.length} fields${xfa ? " (has XFA: check the filled copy by eye)" : ""}`);
})().catch(e => { console.error("ERROR", e.message); process.exit(1); });
