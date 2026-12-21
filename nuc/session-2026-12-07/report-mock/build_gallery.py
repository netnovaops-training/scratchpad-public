"""Moon walk prop gallery (2026-12-07): check each AI-drawn prop against the allow-list, then build a review page with
the props lettered A-T on a moon strip, in colour and in the black-and-white ink view. Props are DATA from the helper
models: anything outside the allow-list (elements, attributes, colours) fails the check and is shown as rejected."""
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

HERE = pathlib.Path(__file__).parent
OK_TAGS = {"g", "path", "rect", "circle", "ellipse", "line", "polygon", "polyline"}
OK_ATTR = {"d", "x", "y", "width", "height", "rx", "ry", "cx", "cy", "r", "x1", "y1", "x2", "y2", "points", "fill",
           "stroke", "stroke-width", "opacity", "transform", "stroke-linecap", "stroke-linejoin", "stroke-dasharray", "stroke-opacity"}
COLOR = re.compile(r"^(#[0-9a-fA-F]{6}|none)$")
NUM = re.compile(r"^[-0-9.eE ,]+$")
TRANSFORM = re.compile(r"^((translate|rotate|scale)\([-0-9., ]+\)\s*)+$")


def check(svg):
    """'' when the prop passes, else the first problem."""
    if "<!" in svg or "<?" in svg:  # no DOCTYPE/entities/processing instructions: blocks XXE and billion-laughs
        return "DOCTYPE, entity or processing instruction not allowed"
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as e:
        return f"not valid XML ({e})"
    if root.tag != "g":
        return "top element is not <g>"
    for el in root.iter():
        if el.tag not in OK_TAGS:
            return f"element <{el.tag}> not allowed"
        if (el.text or "").strip():
            return "text content not allowed"
        for k, v in el.attrib.items():
            if k not in OK_ATTR:
                return f"attribute {k} not allowed"
            if k in ("fill", "stroke") and not COLOR.match(v):
                return f"{k}={v} not a plain colour"
            if k == "transform" and not TRANSFORM.match(v):
                return f"transform {v[:30]} not allowed"
            if k in ("x", "y", "width", "height", "r", "rx", "ry", "cx", "cy", "x1", "y1", "x2", "y2", "points",
                     "opacity", "stroke-width", "stroke-opacity") and not NUM.match(v):
                return f"{k} has non-numbers"
    return ""


ROLE = {"down": "Something went down", "up": "Something went up", "work": "Work session", "finish": "Finish",
        "sky": "Sky", "extra": "Funny extra"}
if __name__ == "__main__":
  props = json.loads((HERE / "moonwalk-props.json").read_text(encoding="utf-8"))
  cards = []
  for p in props:
      why = check(p["svg"])
      ok = not why
      cards.append({"letter": p["letter"], "name": p["name"], "role": ROLE[p["role"]], "ok": ok, "why": why,
                    "svg": p["svg"] if ok else ""})
      print(p["letter"], "ok" if ok else f"REJECTED: {why}")
  tpl = (HERE / "gallery.template.html").read_text(encoding="utf-8")
  out = pathlib.Path(sys.argv[1])
  out.write_text(tpl.replace("__PROPS__", json.dumps(cards).replace("</", "<\\/")), encoding="utf-8")
  print("wrote", out)
