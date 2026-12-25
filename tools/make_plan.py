#!/usr/bin/env python3
"""Write docs/PLAN.md, the plan in tables, from data/. Do not edit that page by hand.

    tools/make_plan.py
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_data import load

def numbers(data):
    """Reference key -> its number in docs/REFERENCES.md (the order of tools/make_references.py)."""
    import glob
    from make_references import TITLES
    files = sorted(glob.glob(str(ROOT / "data" / "references" / "*.json")), key=lambda p: list(TITLES).index(Path(p).stem) if Path(p).stem in TITLES else 99)
    keys = [k for f in files for k in json.load(open(f))]
    return {k: i + 1 for i, k in enumerate(keys)}

def cell(text): return str(text).replace("|", "\\|").replace("\n", " ")

if __name__ == "__main__":
    data = load(); num = numbers(data)
    src = lambda record: ", ".join(f"[{num[k]}](REFERENCES.md)" for k in record["sources"])
    pages = lambda record: "; ".join(str(v) for v in record.get("pages", {}).values())
    agencies, sites = data["agencies"]["agencies"], {s["id"]: s for s in data["sites"]["sites"]}
    hardware = {h["id"]: h for h in data["hardware"]}
    plan, phases, missions = data["phases"]["plan"], data["phases"]["phases"], data["missions"]["missions"]
    out = ["# The plan in tables", "",
           "Made from `data/` by `tools/make_plan.py`; do not edit by hand. Numbers in the last",
           "column are sources in [REFERENCES.md](REFERENCES.md). Read on 25 December 2026.", "",
           "## The plan as a whole", "",
           f"- Announced on {plan['announced']} by {plan['by']}.",
           f"- {plan['totals']['launches']} launches, {plan['totals']['landings']} landings and about {plan['totals']['payload_to_surface_t']} t to the surface through Phase 3. {plan['totals']['note']} ({src(plan['totals'])})",
           f"- Where: {plan['site']['text']} ({src(plan['site'])})",
           f"- Pace: {plan['pace']['text']} ({src(plan['pace'])})",
           f"- Gateway: {plan['gateway']['text']} ({src(plan['gateway'])})"]
    if plan.get("latest_release"):
        r = plan["latest_release"]; out.append(f"- Latest release: {r['what']}, {r['date']}. {r['note']} ({src(r)})")
    if plan.get("placement"):
        pl = plan["placement"]; out.append(f"- {pl['text']} " + "; ".join(f"{x['what']}: {x['value']}" for x in pl["distances"]) + f". ({src(pl)}, page {pages(pl)})")
    for c in plan["cost"]: out.append(f"- Cost: {c['value']}, according to {c['who']}. {c['note']} ({src(c)})")
    out += ["", "## Phases", "", "| | " + " | ".join(f"Phase {p['id']}" for p in phases) + " |", "|---|" + "---|" * len(phases)]
    def row(label, f): out.append(f"| {label} | " + " | ".join(cell(f(p)) for p in phases) + " |")
    row("Name", lambda p: p["name"] + ". Earlier: " + ", ".join(n["name"] for n in p["other_names"]))
    row("In one sentence", lambda p: p.get("definition", ""))
    row("Architecture segment; Artemis missions", lambda p: (lambda g: f"{g['name']}; {g['artemis']}. {g['note']} ({src(g)}, pages {pages(g)})")(p["segment"]) if p.get("segment") else "")
    row("Years", lambda p: f"{p['from']} to {p['to']}. {p['dates_note']}")
    row("Goal", lambda p: p["goal"])
    row("Launches / landings", lambda p: f"{p['launches']} / {p['landings']}")
    row("To the surface", lambda p: f"about {p['payload_to_surface_kg'] // 1000} t")
    row("Landers", lambda p: p["lander_capability"])
    row("Crew", lambda p: p["crew"])
    row("Delivers", lambda p: "; ".join((f"{d['count']} × " if d["count"] else "") + hardware.get(d["hardware"], {"name": d["hardware"]})["name"] for d in p["delivers"]) + "; " + "; ".join(p["also"]))
    row("Done when", lambda p: "; ".join(p["criteria"]))
    row("NASA's goals and what shows they are met", lambda p: "<br>".join(f"**{g['id']} {g['name']}** (page {pages(g)}): " + "; ".join(g["criteria"]) for g in p.get("goals", [])))
    row("Performance figures", lambda p: "<br>".join(f"{k}: {v}" for k, v in p["performance"]["figures"].items()) + f" (page {pages(p['performance'])})" if p.get("performance") else "")
    row("Steps", lambda p: "<br>".join(f"{x['id']}: {x['text']}" for x in p["steps"]["list"]) + f" (page {pages(p['steps'])})" if p.get("steps") else "")
    row("Sources", lambda p: src(p))
    out += ["", "## Partners", "", "| Who | Part | Sources |", "|---|---|---|"]
    for p in plan["partners"]: out.append(f"| {agencies[p['who']]['name']} | {cell(p['role'])} | {src(p)} |")
    out += ["", "## Who goes where, by year", ""]
    for year in sorted({m["year"] for m in missions if m["year"]}):
        out += [f"### {year}", "", "| Mission | Who | Lander | Where | What | Status | Sources |", "|---|---|---|---|---|---|---|"]
        for m in (x for x in missions if x["year"] == year):
            where = sites[m["site"]]["name"] if m["site"] else m["region"]
            people = ", ".join(agencies[a]["name"] for a in m["who"])
            what = m["type"] + (f". Crew: {'; '.join(m['crew'])}" if m["crew"] else "") + (f". Carries: {'; '.join(m['payloads'])}" if m["payloads"] else "") + (f". {m['note']}" if m["note"] else "")
            out.append(f"| {cell(m['name'])} ({m['date']}) | {cell(people)} | {cell(m['lander_name'] or '')} | {cell(where)} | {cell(what)} | {m['status']} | {src(m)} |")
        out.append("")
    undated = [m for m in missions if not m["year"]]
    if undated:
        out += ["### No date", "", "| Mission | Who | Status | Note | Sources |", "|---|---|---|---|---|"]
        for m in undated: out.append(f"| {cell(m['name'])} | {', '.join(agencies[a]['name'] for a in m['who'])} | {m['status']} | {cell(m['note'])} | {src(m)} |")
        out.append("")
    out += ["## Places", "", "| Place | Latitude | Longitude (east) | Position is | Kind | Note | Sources |", "|---|---|---|---|---|---|---|"]
    for s in data["sites"]["sites"]:
        out.append(f"| {cell(s['name'])} | {s['lat']} | {s['lon']} | {s['position']} | {s['kind']} | {cell(s['note'])} | {src(s)} |")
    out += ["", "## Hardware", "", "Each has a model, `sim/components/<id>.usda`, within 5 % of these sizes. \"Assumed\" names what no source gives:",
            "the study took it from pictures or from a similar machine, as each record's note in `data/hardware/` explains.", "",
            "", "\"Element\" is the name NASA's Moon Base volume of 17 December 2026 gives it, with the phases the volume lists it in and the page;",
            "a dash means the volume does not list it as an element. Where NASA's spreadsheet of functions by phase (`nasa-lunar-decomposition-2026`)",
            "allocates the element functions in other phases than the volume ticks, the cell says so.", "",
            "| Hardware | Element in NASA's volume | Maker | Height m | Width × length m | Mass kg | Assumed | Sources |", "|---|---|---|---|---|---|---|---|"]
    def mass(h):
        if not h['mass_kg']: return 'not published'
        what = (h.get('specs') or {}).get('mass_is')
        return f"{h['mass_kg']} ({cell(what)})" if what else str(h['mass_kg'])
    def element(h):
        e = h.get("element")
        if not e: return "-"
        text = f"{e['name']}: Phase {', '.join(str(x) for x in e['phases'])} (page {e['page']})" + (f". {e['note']}" if e.get("note") else ".")
        a = e.get("allocated")
        if a and (a["phases"] != e["phases"] or a.get("note")):
            text += f" Spreadsheet, column '{a['name']}': functions in Phase {', '.join(str(x) for x in a['phases'])}." + (f" {a['note']}" if a.get("note") else "")
        return text
    for h in data["hardware"]:
        makers = h["maker"] if isinstance(h["maker"], list) else [h["maker"]]
        out.append(f"| {cell(h['name'])} | {cell(element(h))} | {cell(', '.join(agencies[m]['name'] for m in makers if m))} | {h['height_m']} | {h['width_m']} × {h['length_m']} | {mass(h)} | {cell(', '.join(h.get('assumed') or []) or 'nothing')} | {src(h)} |")
    out.append("")
    (ROOT / "docs" / "PLAN.md").write_text("\n".join(out))
    # The short form of the same tables, between two markers of README.md.
    short = ["| | " + " | ".join(f"Phase {p['id']}: {p['name']}" for p in phases) + " |", "|---|" + "---|" * len(phases)]
    def srow(label, f): short.append(f"| {label} | " + " | ".join(cell(f(p)) for p in phases) + " |")
    srow("Years", lambda p: f"{p['from']} to {p['to']}")
    srow("Launches / landings", lambda p: f"{p['launches']} / {p['landings']}")
    srow("To the surface", lambda p: f"about {p['payload_to_surface_kg'] // 1000} t")
    srow("Crew", lambda p: p["crew"])
    srow("Goal", lambda p: p["goal"])
    short += ["", "### Who goes where", "", "Status on 25 December 2026. \"No site published\" is the truth for most missions after 2028;",
              "the full tables with crews, payloads and sources are in [docs/PLAN.md](docs/PLAN.md).", "",
              "| Year | Mission | Who | Where | Status |", "|---|---|---|---|---|"]
    for m in sorted((x for x in missions if x["year"]), key=lambda x: x["year"]):
        where = sites[m["site"]]["name"] if m["site"] else m["region"]
        short.append(f"| {m['year']} | {cell(m['name'])} | {cell(', '.join(agencies[a]['name'] for a in m['who']))} | {cell(where)} | {m['status']} |")
    readme = ROOT / "README.md"; text = readme.read_text(); a, b = "<!-- plan:start -->", "<!-- plan:end -->"
    if a in text and b in text:
        readme.write_text(text[:text.index(a) + len(a)] + "\n" + "\n".join(short) + "\n" + text[text.index(b):])
    print("docs/PLAN.md:", len(out), "lines")
