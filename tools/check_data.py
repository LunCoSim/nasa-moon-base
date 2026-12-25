#!/usr/bin/env python3
"""Check the twin's facts: every record names sources that exist, every pin is on
the Moon, every id that one file uses is defined in another.

    tools/check_data.py              check data/; exit 1 on any error
    tools/check_data.py --strict     also fail when hardware or its model is missing
    tools/check_data.py --self-test  show that broken data is caught
"""
import copy, glob, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSITIONS = {"published", "feature", "estimated"}
SITE_KINDS = {"base", "landing", "candidate", "feature"}
STATUSES = {"landed", "failed", "flown", "in-flight", "planned", "proposed", "cancelled"}

def load(root=ROOT):
    d = root / "data"
    data = {"references": {}, "duplicate_references": [], "hardware": [], "root": root}
    for f in sorted(glob.glob(str(d / "references" / "*.json"))):
        for key, value in json.load(open(f)).items():
            if key in data["references"]: data["duplicate_references"].append(key)
            data["references"][key] = value
    for f in sorted(glob.glob(str(d / "hardware" / "*.json"))):
        data["hardware"] += json.load(open(f))["hardware"]
    for name in ("agencies", "sites", "missions", "phases"):
        data[name] = json.load(open(d / f"{name}.json"))
    return data

def check(data, strict=False):
    """Return (errors, warnings) as lists of sentences."""
    errors, warnings = [], []
    refs = data["references"]
    def sources(where, record):
        got = record.get("sources")
        if not got: errors.append(f"{where}: no sources")
        for key in got or []:
            if key not in refs: errors.append(f"{where}: source '{key}' is not in data/references/")
    def unique(where, ids):
        seen = set()
        for i in ids:
            if i in seen: errors.append(f"{where}: id '{i}' is used twice")
            seen.add(i)
        return seen
    for key in data["duplicate_references"]: errors.append(f"references: key '{key}' is defined twice")
    for key, r in refs.items():
        for field in ("title", "publisher", "url", "used_for"):
            if not r.get(field): errors.append(f"reference {key}: no {field}")
        if not str(r.get("url", "")).startswith("http"): errors.append(f"reference {key}: url is not a web address")

    groups, agencies = data["agencies"]["groups"], data["agencies"]["agencies"]
    for key, a in agencies.items():
        if a.get("group") not in groups: errors.append(f"agency {key}: group '{a.get('group')}' is not defined")

    sites = unique("sites", [s["id"] for s in data["sites"]["sites"]])
    for s in data["sites"]["sites"]:
        w = f"site {s['id']}"
        sources(w, s)
        if not -90 <= s["lat"] <= 90: errors.append(f"{w}: latitude {s['lat']} is off the Moon")
        if not -180 <= s["lon"] <= 180: errors.append(f"{w}: longitude {s['lon']} is not between -180 and 180")
        if s["position"] not in POSITIONS: errors.append(f"{w}: position '{s['position']}' is not one of {sorted(POSITIONS)}")
        if s["kind"] not in SITE_KINDS: errors.append(f"{w}: kind '{s['kind']}' is not one of {sorted(SITE_KINDS)}")

    hardware = unique("hardware", [h["id"] for h in data["hardware"]])
    for h in data["hardware"]:
        w = f"hardware {h['id']}"
        sources(w, h)
        for field in ("height_m", "width_m", "length_m"):
            if not isinstance(h.get(field), (int, float)) or h[field] <= 0: errors.append(f"{w}: {field} is missing or not positive")
        for maker in h.get("maker", []):
            if maker not in agencies: errors.append(f"{w}: maker '{maker}' is not in data/agencies.json")
        if not (data["root"] / h.get("component", "missing")).exists():
            (errors if strict else warnings).append(f"{w}: model {h.get('component')} does not exist")
    def known_hardware(where, id):
        if id not in hardware: (errors if strict else warnings).append(f"{where}: hardware '{id}' is not in data/hardware/")

    unique("missions", [m["id"] for m in data["missions"]["missions"]])
    for m in data["missions"]["missions"]:
        w = f"mission {m['id']}"
        sources(w, m)
        for a in m["who"]:
            if a not in agencies: errors.append(f"{w}: '{a}' is not in data/agencies.json")
        if not m["who"]: errors.append(f"{w}: nobody is named")
        if m["site"] is None:
            if not m.get("region"): errors.append(f"{w}: neither a site nor a region")
        elif m["site"] not in sites: errors.append(f"{w}: site '{m['site']}' is not in data/sites.json")
        if m["status"] not in STATUSES: errors.append(f"{w}: status '{m['status']}' is not one of {sorted(STATUSES)}")
        if m["year"] is not None and not 2020 <= m["year"] <= 2045: errors.append(f"{w}: year {m['year']} is out of range")
        if m["phase"] not in (None, 1, 2, 3): errors.append(f"{w}: phase {m['phase']} is not 1, 2 or 3")
        if m["lander"]: known_hardware(w, m["lander"])
        first = re.search(r"\d{4}", str(m["date"]))           # the year of the timeline is the first year the date names
        if first and m["year"] != int(first.group(0)): errors.append(f"{w}: the date '{m['date']}' begins in {first.group(0)}, but the year is {m['year']}")
        span = {p["id"]: (p["from"], p["to"]) for p in data["phases"]["phases"]}.get(m["phase"])
        if span and m["year"] is not None and not span[0] <= m["year"] <= span[1]:
            errors.append(f"{w}: is counted in phase {m['phase']} ({span[0]} to {span[1]}), but flies in {m['year']}")

    plan = data["phases"]["plan"]
    for part in ("totals", "site", "pace", "gateway"): sources(f"plan {part}", plan[part])
    if plan["site"]["pin"] not in sites: errors.append(f"plan site: pin '{plan['site']['pin']}' is not in data/sites.json")
    for i, c in enumerate(plan["cost"]): sources(f"plan cost {i + 1}", c)
    for p in plan["partners"]:
        sources(f"plan partner {p['who']}", p)
        if p["who"] not in agencies: errors.append(f"plan partner '{p['who']}' is not in data/agencies.json")
    phases = data["phases"]["phases"]
    for p in phases:
        w = f"phase {p['id']}"
        sources(w, p)
        if p["from"] > p["to"]: errors.append(f"{w}: ends before it begins")
        for item in p["delivers"]:
            sources(f"{w} delivers {item['hardware']}", item)
            known_hardware(w, item["hardware"])
            if item["count"] is not None and (not isinstance(item["count"], int) or item["count"] < 1):
                errors.append(f"{w} delivers {item['hardware']}: the count {item['count']} is not a whole number of one or more")
    for a, b in zip(phases, phases[1:]):
        if b["from"] < a["to"] or b["id"] != a["id"] + 1: errors.append(f"phase {b['id']}: does not follow phase {a['id']} (it begins in {b['from']}, phase {a['id']} ends in {a['to']})")
    totals = plan["totals"]                                 # the plan's totals are the sums of its phases
    for key in ("launches", "landings"):
        if sum(p[key] for p in phases) != totals[key]: errors.append(f"plan totals: {totals[key]} {key}, but the phases add up to {sum(p[key] for p in phases)}")
    if abs(sum(p["payload_to_surface_kg"] for p in phases) / 1000 - totals["payload_to_surface_t"]) > 1:
        errors.append(f"plan totals: {totals['payload_to_surface_t']} t to the surface, but the phases add up to {sum(p['payload_to_surface_kg'] for p in phases) / 1000:g} t")
    for h in data["hardware"]:
        if h.get("phase") not in (None, 1, 2, 3): errors.append(f"hardware {h['id']}: phase {h['phase']} is not 1, 2 or 3")
        delivered_in = [p["id"] for p in phases if h["id"] in [d["hardware"] for d in p["delivers"]]]
        if h.get("phase") is not None and delivered_in and h["phase"] != delivered_in[0]:
            errors.append(f"hardware {h['id']}: its phase is {h['phase']}, but data/phases.json first delivers it in phase {delivered_in[0]}")
    # a page number belongs to one of the record's own sources; an element names a source that exists
    # Physics: every model has a mass as it stands on the Moon, and the mass says where it comes from.
    rules = json.load(open(data["root"] / "data" / "physics.json")) if (data["root"] / "data" / "physics.json").exists() else None
    if rules is None: errors.append("data/physics.json is not there")
    share = rules["landed_mass"]["fraction_of_fuelled"] if rules else 0.0
    for h in data["hardware"]:
        w, ph, specs = f"hardware {h['id']}", h.get("physics"), h.get("specs", {})
        if not isinstance(ph, dict): errors.append(f"{w}: no physics block (its mass as it stands on the Moon, or static)"); continue
        if ph.get("static"):
            if "mass_kg" in ph: errors.append(f"{w}: physics is static, so it needs no mass")
            if not ph.get("why"): errors.append(f"{w}: physics is static without saying why")
            continue
        mass = ph.get("mass_kg")
        if not isinstance(mass, (int, float)) or isinstance(mass, bool) or mass <= 0: errors.append(f"{w}: physics.mass_kg must be a mass above zero"); continue
        derived = {"mass_kg": lambda: h["mass_kg"], "dry": lambda: specs["dry_mass_kg"], "dry+payload": lambda: specs["dry_mass_kg"] + specs["payload_to_surface_kg"],
                   "mass_kg+payload": lambda: h["mass_kg"] + specs["payload_to_surface_kg"], "fraction": lambda: round(share * h["mass_kg"])}
        rule = ph.get("from")
        if rule is None:
            if not ph.get("assumed"): errors.append(f"{w}: physics.mass_kg has neither a rule (`from`) nor `assumed`")
        elif rule not in derived: errors.append(f"{w}: physics.from '{rule}' is not one of {', '.join(derived)}")
        else:
            try: want = derived[rule]()
            except (KeyError, TypeError): errors.append(f"{w}: physics.from is '{rule}', but the record lacks a number that rule needs"); want = None
            if want is not None and abs(want - mass) > 0.5: errors.append(f"{w}: physics.mass_kg is {mass}, but '{rule}' gives {want}")
            if rule == "fraction" and not ph.get("assumed"): errors.append(f"{w}: a mass taken as a share of the fuelled mass is assumed and must say so")
        if ph.get("assumed") and not ph.get("why"): errors.append(f"{w}: physics.mass_kg is assumed without saying why")
        if isinstance(h.get("mass_kg"), (int, float)) and mass > h["mass_kg"] + specs.get("payload_to_surface_kg", 0) + 0.5:
            errors.append(f"{w}: physics.mass_kg {mass} is more than the published mass {h['mass_kg']} with its cargo")
        drive = ph.get("drive")
        if drive is not None:
            speed = drive.get("speed_kmh") if isinstance(drive, dict) else None
            if not isinstance(drive, dict): errors.append(f"{w}: physics.drive must be a block: its top speed and where that comes from")
            elif drive.get("speed_from") == "specs.speed_kmh":
                if not isinstance(specs.get("speed_kmh"), (int, float)) or specs["speed_kmh"] <= 0: errors.append(f"{w}: physics.drive takes its speed from specs.speed_kmh, which the record lacks")
                if "specs.speed_kmh" in h.get("assumed", []): errors.append(f"{w}: physics.drive takes specs.speed_kmh as published, but the record lists it as assumed")
            elif not isinstance(speed, (int, float)) or isinstance(speed, bool) or speed <= 0: errors.append(f"{w}: physics.drive needs a top speed: `speed_from` 'specs.speed_kmh' or a `speed_kmh` above zero")
            elif not drive.get("assumed") or not drive.get("why"): errors.append(f"{w}: physics.drive.speed_kmh is the twin's own number: it must say `assumed` and `why`")
            if not isinstance(specs.get("wheels"), int) or specs["wheels"] < 4 or specs["wheels"] % 2: errors.append(f"{w}: a record that drives needs specs.wheels, an even number of four or more")
        com = ph.get("centre_of_mass_m")
        if com is not None and (not isinstance(com, list) or len(com) != 3 or not ph.get("why")): errors.append(f"{w}: physics.centre_of_mass_m must be three numbers with a reason")
    if rules:
        for key in ("contact", "landed_mass", "vehicles"):
            for name in rules[key].get("assumed", []):
                if name not in rules[key]: errors.append(f"data/physics.json {key}: 'assumed' names '{name}', which is not there")

    def paged(where, record):
        for key in record.get("pages", {}):
            if key not in record.get("sources", []): errors.append(f"{where}: gives a page of '{key}', which is not among its sources")
    paged("plan site", plan["site"])
    if "placement" in plan: sources("plan placement", plan["placement"]); paged("plan placement", plan["placement"])
    for p in data["phases"]["phases"]:
        paged(f"phase {p['id']}", p)
        if "segment" in p: sources(f"phase {p['id']} segment", p["segment"]); paged(f"phase {p['id']} segment", p["segment"])
        for g in p.get("goals", []): sources(f"phase {p['id']} goal {g['id']}", g); paged(f"phase {p['id']} goal {g['id']}", g)
        for item in p["delivers"]: paged(f"phase {p['id']} delivers {item['hardware']}", item)
    for h in data["hardware"]:
        paged(f"hardware {h['id']}", h)
        e = h.get("element")
        if e is not None:
            if e.get("source") not in refs: errors.append(f"hardware {h['id']}: its element names the source '{e.get('source')}', which is not in data/references/")
            if not e.get("page") or not set(e.get("phases") or [0]) <= {1, 2, 3}: errors.append(f"hardware {h['id']}: its element needs a page and phases from 1 to 3")
            a = e.get("allocated")      # the same element in NASA's spreadsheet of functions by phase
            if a is not None and (a.get("source") not in refs or not a.get("name") or not a.get("phases") or not set(a["phases"]) <= {1, 2, 3}):
                errors.append(f"hardware {h['id']}: its element's allocation needs a name, a source that exists and phases from 1 to 3")
    return errors, warnings

def self_test():
    """Break a copy of the data in known ways; each must be reported."""
    good = load()
    def broken(change, expect):
        data = copy.deepcopy(good); change(data)
        errors, _ = check(data)
        hit = any(expect in e for e in errors)
        print(("PASS" if hit else "FAIL"), "caught:" if hit else "missed:", expect)
        return hit
    results = [
        broken(lambda d: d["sites"]["sites"][0].update(sources=[]), "no sources"),
        broken(lambda d: d["sites"]["sites"][0].update(lat=-95.0), "is off the Moon"),
        broken(lambda d: d["sites"]["sites"][1].update(lon=222.85), "is not between -180 and 180"),
        broken(lambda d: d["missions"]["missions"][0].update(site="nowhere"), "is not in data/sites.json"),
        broken(lambda d: d["missions"]["missions"][0].update(sources=["made-up"]), "is not in data/references/"),
        broken(lambda d: d["missions"]["missions"][0].update(who=["nobody"]), "is not in data/agencies.json"),
        broken(lambda d: d["phases"]["phases"][0]["goals"][0].update(pages={"made-up": "1"}), "which is not among its sources"),
        broken(lambda d: next(h for h in d["hardware"] if h.get("element"))["element"].update(source="made-up"), "its element names the source"),
        broken(lambda d: next(m for m in d["missions"]["missions"] if m["year"] == 2027).update(date="2031"), "but the year is"),
        broken(lambda d: next(m for m in d["missions"]["missions"] if m["year"] == 2027).update(phase=3), "but flies in 2027"),
        broken(lambda d: d["phases"]["phases"][1].update({"from": 2040, "to": 2041}), "does not follow phase"),
        broken(lambda d: d["phases"]["plan"]["totals"].update(launches=99), "but the phases add up to 81"),
        broken(lambda d: d["phases"]["phases"][0]["delivers"][0].update(count=-3), "is not a whole number of one or more"),
        broken(lambda d: next(h for h in d["hardware"] if h["id"] == "landing-pad").update(phase=3), "first delivers it in phase 2"),
        broken(lambda d: next(h for h in d["hardware"] if (h.get("element") or {}).get("allocated"))["element"]["allocated"].update(phases=[4]), "its element's allocation needs"),
        broken(lambda d: next(h for h in d["hardware"] if h["id"] == "viper").pop("physics"), "no physics block"),
        broken(lambda d: next(h for h in d["hardware"] if h["id"] == "viper")["physics"].update(mass_kg=900), "but 'mass_kg' gives 450"),
        broken(lambda d: next(h for h in d["hardware"] if h["id"] == "habitat-us")["physics"].pop("assumed"), "neither a rule"),
        broken(lambda d: next(h for h in d["hardware"] if h["id"] == "nova-c")["physics"].update(mass_kg=5000, **{"from": "mass_kg"}), "but 'mass_kg' gives 1908"),
        broken(lambda d: next(h for h in d["hardware"] if h["id"] == "landing-pad")["physics"].update(mass_kg=10), "so it needs no mass"),
        broken(lambda d: next(h for h in d["hardware"] if h["id"] == "viper")["physics"]["drive"].pop("why"), "must say `assumed` and `why`"),
        broken(lambda d: next(h for h in d["hardware"] if h["id"] == "ltv-clv1")["specs"].pop("speed_kmh"), "which the record lacks"),
    ]
    return all(results)

if __name__ == "__main__":
    if "--self-test" in sys.argv: sys.exit(0 if self_test() else 1)
    data = load()
    errors, warnings = check(data, strict="--strict" in sys.argv)
    for w in warnings: print("warning:", w)
    for e in errors: print("ERROR:", e)
    print(f"{len(data['references'])} references, {len(data['sites']['sites'])} sites, {len(data['missions']['missions'])} missions, "
          f"{len(data['phases']['phases'])} phases, {len(data['hardware'])} pieces of hardware: {len(errors)} errors, {len(warnings)} warnings")
    sys.exit(1 if errors else 0)
