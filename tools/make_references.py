#!/usr/bin/env python3
"""Write docs/REFERENCES.md from data/references/*.json and count where each source is used.

    tools/make_references.py
"""
import glob, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TITLES = {"plan": "The plan, the missions and the sites", "terrain": "Terrain and maps",
          "hardware-landers": "Landers", "hardware-surface": "Rovers and base equipment", "base": "Layout of the base"}

def uses():
    """How many records of data/ name each reference key."""
    count = {}
    def walk(node):
        if isinstance(node, dict):
            for key in node.get("sources", []) if isinstance(node.get("sources"), list) else []: count[key] = count.get(key, 0) + 1
            if isinstance(node.get("source"), str): count[node["source"]] = count.get(node["source"], 0) + 1      # an element and its allocation name one source
            for v in node.values(): walk(v)
        elif isinstance(node, list):
            for v in node: walk(v)
    for f in glob.glob(str(ROOT / "data" / "*.json")) + glob.glob(str(ROOT / "data" / "hardware" / "*.json")): walk(json.load(open(f)))
    return count

def cell(text): return str(text).replace("|", "\\|").replace("\n", " ")

if __name__ == "__main__":
    used = uses()
    out = ["# References", "",
           "Every fact in `data/` names its sources by the keys below; this page is made from",
           "`data/references/*.json` by `tools/make_references.py`. Do not edit it by hand.",
           "\"Records\" is how many records of `data/` name the source. What the study assumed",
           "itself is in [MODEL.md](MODEL.md).", ""]
    n = 0
    for f in sorted(glob.glob(str(ROOT / "data" / "references" / "*.json")), key=lambda p: list(TITLES).index(Path(p).stem) if Path(p).stem in TITLES else 99):
        refs = json.load(open(f))
        out += [f"## {TITLES.get(Path(f).stem, Path(f).stem)}", "", "| # | Key | Source | Used for | Records |", "|---|---|---|---|---|"]
        for key, r in refs.items():
            n += 1
            when = ", ".join(x for x in (r.get("date"), f"read {r['read']}" if r.get("read") else "") if x)
            out.append(f"| {n} | `{key}` | {cell(r['publisher'])}, [{cell(r['title'])}]({r['url']}){', ' + when if when else ''} | {cell(r['used_for'])} | {used.get(key, 0)} |")
        out.append("")
    (ROOT / "docs" / "REFERENCES.md").write_text("\n".join(out))
    print(n, "references written to docs/REFERENCES.md")
