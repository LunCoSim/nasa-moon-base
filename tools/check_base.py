#!/usr/bin/env python3
"""Check the layout of the base, data/base.json, against the terrain and the plan.

    tools/check_base.py              check every phase; exit 1 on any error
    tools/check_base.py --table      also print where each item stands (height, slope)
    tools/check_base.py --self-test  break a copy of the layout in known ways; each must be reported

What is checked, for each of the three phases (docs/BASE.md explains the rules):

  - every item names hardware of data/hardware/, a zone, sources that exist, and
    says that its position is the study's choice;
  - every item comes from a mission of data/missions.json or from what
    data/phases.json says the phase delivers;
  - everything a phase delivers stands in the scene with NASA's number, or is
    listed as not drawn with the missions that take it somewhere else;
  - the ground under each item is no steeper than the rule for its kind;
  - no two items stand in the same place;
  - the separations of the rules hold: landings away from the base, the reactor
    away from people and out of their sight, solar towers under an open horizon,
    the radio tower in sight of the zones, cargo landers parked beyond 2 km,
    remote regions far enough and with power of their own, no solar tower in a
    lander's shadow;
  - a phase removes only what stood there before, and says why. (A later phase
    keeps everything else by construction; the scene tests check the scenes.)

Needs Python and the prepared terrain (.cache/terrain/ridge); LunCoSim is not used.
"""
import copy, json, math, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import sites                                          # noqa: E402  (the terrain agent's module)
from build.usd import ROOT                                       # noqa: E402

LANDERS = {"cargo-lander", "crew-lander"}
NAME = re.compile(r"^[A-Z][A-Za-z0-9]*$")

# ---------------------------------------------------------------- data
def read(path):
    return json.loads((ROOT / path).read_text())

def load():
    hardware = {}
    for f in sorted((ROOT / "data" / "hardware").glob("*.json")):
        for h in json.loads(f.read_text())["hardware"]: hardware[h["id"]] = h
    references = {}
    for f in sorted((ROOT / "data" / "references").glob("*.json")): references.update(json.loads(f.read_text()))
    return {"base": read("data/base.json"), "hardware": hardware, "references": references,
            "phases": {p["id"]: p for p in read("data/phases.json")["phases"]},
            "missions": {m["id"]: m for m in read("data/missions.json")["missions"]},
            "sites": {s["id"]: s for s in read("data/sites.json")["sites"]}}

def present(base, phase):
    """The items standing in the scene of a phase, by name: every earlier phase's, less what was removed."""
    out = {}
    for p in base["phases"]:
        if p["id"] > phase: break
        for r in p.get("removes", []): out.pop(r["name"], None)
        for item in p["adds"]: out[item["name"]] = dict(item, phase=p["id"])
    return out

# ---------------------------------------------------------------- terrain
class Ground:
    """The ridge terrain seen from the base pin: metres east and north of the pin."""
    def __init__(self, site, terrain=None):
        self.t = terrain or sites.RIDGE
        self.x0, self.y0, self.z0 = self.t.ground(site["lat"], site["lon"])
    def scene(self, east, north):
        """Scene (x, y, z) of the ground at a place given in metres east and north of the pin."""
        x, z = self.x0 + east, self.z0 - north
        return x, self.t.ground_y(x, z), z
    def y(self, east, north):
        return self.scene(east, north)[1]
    def on_map(self, east, north, margin=100.0):
        return max(abs(self.x0 + east), abs(self.z0 - north)) <= self.t.span / 2 - margin
    def plane(self, east, north, radius):
        """The flat surface that best fits the terrain's samples within `radius` of a place:
        (slope in degrees, its upward normal in scene axes). The terrain has one height every
        20 m, so nothing smaller than that is seen."""
        s = self.t.spacing; k = int(math.ceil(radius / s)); pts = []
        x0, _, z0 = self.scene(east, north)
        i0, j0 = round((x0 + self.t.span / 2) / s), round((z0 + self.t.span / 2) / s)
        for j in range(j0 - k, j0 + k + 1):
            for i in range(i0 - k, i0 + k + 1):
                x, z = i * s - self.t.span / 2, j * s - self.t.span / 2
                if math.hypot(x - x0, z - z0) <= radius + 1e-6: pts.append((x - x0, z - z0, self.t.ground_y(x, z)))
        n = len(pts); sx = sum(p[0] for p in pts); sz = sum(p[1] for p in pts); sy = sum(p[2] for p in pts)
        sxx = sum(p[0] * p[0] for p in pts); szz = sum(p[1] * p[1] for p in pts); sxz = sum(p[0] * p[1] for p in pts)
        sxy = sum(p[0] * p[2] for p in pts); szy = sum(p[1] * p[2] for p in pts)
        # least squares for y = a x + b z + c
        m = [[sxx, sxz, sx, sxy], [sxz, szz, sz, szy], [sx, sz, n, sy]]
        for c in range(3):
            p = max(range(c, 3), key=lambda r: abs(m[r][c])); m[c], m[p] = m[p], m[c]
            for r in range(3):
                if r != c:
                    f = m[r][c] / m[c][c]
                    m[r] = [v - f * w for v, w in zip(m[r], m[c])]
        a, b = m[0][3] / m[0][0], m[1][3] / m[1][1]
        length = math.sqrt(a * a + b * b + 1)
        return math.degrees(math.atan(math.hypot(a, b))), (-a / length, 1 / length, -b / length)
    def seat(self, east, north, radius, clear=True):
        """(height, upward normal) of the flat surface on which something of this footprint radius can be
        set down at a place: the plane that best fits the ground on rings under the footprint, raised
        (`clear`) until it touches the highest of them. The ground is curved, so a wide lander set on
        the plane through its centre would start with a foot in the ground."""
        pts = [(0.0, 0.0, self.y(east, north))]
        for r in (radius / 2, radius):
            for k in range(12):
                a = 2 * math.pi * k / 12; de, dn = r * math.sin(a), r * math.cos(a)
                pts.append((de, -dn, self.y(east + de, north + dn)))          # scene x is east, scene z is south
        n = len(pts); sxx = sum(p[0] * p[0] for p in pts); szz = sum(p[1] * p[1] for p in pts)
        a = sum(p[0] * p[2] for p in pts) / sxx; b = sum(p[1] * p[2] for p in pts) / szz; c = sum(p[2] for p in pts) / n    # the rings are symmetric
        if clear: c += max(p[2] - (a * p[0] + b * p[1] + c) for p in pts)     # what is built into the ground lies in it instead
        length = math.sqrt(a * a + b * b + 1)
        return c, (-a / length, 1 / length, -b / length)
    def blocked(self, a, b, lift_a, lift_b, step=10.0):
        """By how many metres the terrain rises above the straight line from `lift_a` metres above
        place a to `lift_b` above place b (negative: the line is clear by that much)."""
        ya, yb = self.y(*a) + lift_a, self.y(*b) + lift_b
        d = math.dist(a, b); n = max(2, int(d / step)); worst = -1e9
        for i in range(1, n):
            f = i / n
            worst = max(worst, self.y(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f) - (ya + (yb - ya) * f))
        return worst
    def open_horizon(self, east, north, lift, sun_deg, step_deg=10):
        """The share of compass directions in which a Sun `sun_deg` above the horizon is seen from
        `lift` metres above a place, over the terrain of this map only."""
        y0 = self.y(east, north) + lift; seen = 0; n = 360 // step_deg
        for k in range(n):
            az = math.radians(k * step_deg); sa, ca = math.sin(az), math.cos(az); d = 40.0; clear = True
            while self.on_map(east + d * sa, north + d * ca, 30.0):
                if math.degrees(math.atan2(self.y(east + d * sa, north + d * ca) - y0, d)) >= sun_deg: clear = False; break
                d += 40.0 if d < 2000 else 120.0
            seen += clear
        return seen / n

def footprint(h):
    """Radius of the circle that holds a piece of hardware's footprint."""
    return max(h["width_m"], h["length_m"]) / 2

def slope_class(h):
    kind = h["kind"]
    if kind in LANDERS or kind == "pad": return "landers"
    if kind == "habitat": return "habitats"
    if kind in ("power", "comms"): return "power"
    return "vehicles"

def stand(ground, item, h):
    """Where an item stands: scene position, slope of the ground around it, and the upward normal of
    the ground under its own footprint. The slope is the one the rules speak of, over at least 30 m.
    The position and the normal seat the item: tipped to the ground under its footprint and just high
    enough that no part of the footprint starts inside the ground, so that it can settle under gravity."""
    x, _, z = ground.scene(item["east_m"], item["north_m"])
    slope, _ = ground.plane(item["east_m"], item["north_m"], max(30.0, footprint(h) + 20.0))
    y, normal = ground.seat(item["east_m"], item["north_m"], footprint(h), clear=not h.get("physics", {}).get("static"))
    return (x, y, z), slope, normal

# ---------------------------------------------------------------- the check
def check(data, ground=None):
    """Return the faults as a list of sentences; empty when the layout is sound."""
    base, hardware, refs, errors = data["base"], data["hardware"], data["references"], []
    def sources(where, record):
        if not record.get("sources"): errors.append(f"{where}: no sources")
        for key in record.get("sources", []):
            if key not in refs: errors.append(f"{where}: source '{key}' is not in data/references/")
    if base["site"] not in data["sites"]: return [f"site '{base['site']}' is not in data/sites.json"]
    ground = ground or Ground(data["sites"][base["site"]])
    rules, zones = base["rules"], base["zones"]
    for key, rule in rules.items():
        if rule.get("assumed"):
            if not rule.get("why"): errors.append(f"rule {key}: assumed, but does not say why")
        else: sources(f"rule {key}", rule)
    for key, z in zones.items():
        if not NAME.match(key): errors.append(f"zone {key}: not a name a prim can have")
        if "position" not in z.get("assumed", []): errors.append(f"zone {key}: 'assumed' must name the position, which no source gives")
    if not base["epoch"].get("why"): errors.append("epoch: does not say why this moment was chosen")

    seen_names, before = set(), {}
    for phase in base["phases"]:
        p = phase["id"]; plan = data["phases"].get(p)
        if plan is None: errors.append(f"phase {p}: not in data/phases.json"); continue
        for r in phase.get("removes", []):
            if r["name"] not in before: errors.append(f"phase {p}: removes '{r['name']}', which is not there")
            if not r.get("why"): errors.append(f"phase {p}: removes '{r['name']}' without saying why")
        for item in phase["adds"]:
            w = f"phase {p} {item.get('name')}"
            if not NAME.match(item.get("name", "")): errors.append(f"{w}: not a name a prim can have")
            if item["name"] in seen_names: errors.append(f"{w}: the name is used twice")
            seen_names.add(item["name"])
            sources(w, item)
            if "position" not in item.get("assumed", []): errors.append(f"{w}: 'assumed' must name the position, which no source gives")
            if item["hardware"] not in hardware: errors.append(f"{w}: hardware '{item['hardware']}' is not in data/hardware/"); continue
            if not (ROOT / hardware[item["hardware"]]["component"]).exists(): errors.append(f"{w}: model {hardware[item['hardware']]['component']} does not exist")
            if item.get("zone") not in zones: errors.append(f"{w}: zone '{item.get('zone')}' is not defined")
            origin = item.get("from", {})
            if "mission" in origin:
                for m in origin["mission"] if isinstance(origin["mission"], list) else [origin["mission"]]:
                    if m not in data["missions"]: errors.append(f"{w}: mission '{m}' is not in data/missions.json"); continue
                    if data["missions"][m]["site"] not in (None, base["site"]):
                        errors.append(f"{w}: mission '{m}' goes to {data['missions'][m]['site']}, not to this site")
                    if (data["missions"][m].get("phase") or 0) > p:      # nothing stands before the mission that brings it
                        errors.append(f"{w}: mission '{m}' belongs to phase {data['missions'][m]['phase']}, later than this one")
            if "delivers" in origin:
                q = data["phases"].get(origin["delivers"])
                if q is None or item["hardware"] not in [d["hardware"] for d in q["delivers"]]:
                    errors.append(f"{w}: phase {origin['delivers']} does not deliver '{item['hardware']}' in data/phases.json")
                if isinstance(origin["delivers"], int) and origin["delivers"] > p:
                    errors.append(f"{w}: is said to come with phase {origin['delivers']}, later than this one")
            if "also" in origin and origin["also"] not in plan["also"]: errors.append(f"{w}: '{origin['also']}' is not under 'also' of phase {p} in data/phases.json")
            if not ({"mission", "delivers", "also"} & set(origin)): errors.append(f"{w}: 'from' names no mission and no entry of data/phases.json")

        now = present(base, p)
        errors += delivered(data, phase, plan, now)
        errors += standing(data, p, now, ground)
        before = now
    return errors

def delivered(data, phase, plan, now):
    """Everything data/phases.json says the phase delivers is in the scene with NASA's number, or listed as not drawn."""
    errors, base, p = [], data["base"], phase["id"]
    skipped = {n["hardware"]: n for n in phase.get("not_drawn", [])}
    for hw, n in skipped.items():
        w = f"phase {p} not drawn {hw}"
        if not n.get("why"): errors.append(f"{w}: does not say why")
        if not n.get("sources"): errors.append(f"{w}: no sources")
        for key in n.get("sources", []):
            if key not in data["references"]: errors.append(f"{w}: source '{key}' is not in data/references/")
        if hw not in [d["hardware"] for d in plan["delivers"]]: errors.append(f"{w}: phase {p} does not deliver it in data/phases.json")
        for m in n.get("missions", []):
            if m not in data["missions"]: errors.append(f"{w}: mission '{m}' is not in data/missions.json")
            elif data["missions"][m]["site"] == base["site"]: errors.append(f"{w}: mission '{m}' does come to this site")
        # a lander may be left out only when no mission of the phase brings it here
        for m in data["missions"].values():
            if m["lander"] == hw and m["phase"] == p and m["site"] == base["site"]:
                errors.append(f"{w}: mission '{m['id']}' lands it on this site, so it must be drawn")
    for d in plan["delivers"]:
        hw = d["hardware"]; w = f"phase {p} delivers {hw}"
        added = [i for i in phase["adds"] if i["hardware"] == hw]
        if hw in skipped:
            if added: errors.append(f"{w}: listed as not drawn, yet {len(added)} stand in the scene")
            continue
        standing_now = [i for i in now.values() if i["hardware"] == hw]
        if d["count"] is None:
            if not added: errors.append(f"{w}: none is added in this phase and it is not listed as not drawn")
            for i in added:
                named = i.get("from", {}).get("mission")
                if isinstance(named, str) and data["missions"].get(named, {}).get("site") == base["site"]: continue   # NASA names this one for this site
                if "count" not in i.get("assumed", []): errors.append(f"phase {p} {i['name']}: NASA gives no number of '{hw}', so 'assumed' must name the count")
        elif len(standing_now) != d["count"]:
            errors.append(f"{w}: data/phases.json says {d['count']}, the scene has {len(standing_now)}")
    return errors

PHYSICS = read("data/physics.json")
_TIPS = {}
def tip_deg(hardware_id):
    """The slope in degrees on which a model would tip over, from its mass and collision shapes; None for a fixed obstacle."""
    if not _TIPS:
        import check_physics
        from build import physics
        for record, _, solids, _ in check_physics.models():
            _TIPS[record["id"]] = None if solids is None else physics.stability(solids, physics.mass_properties(record, solids)["com"])["tip_deg"]
    return _TIPS.get(hardware_id)

def standing(data, p, now, ground):
    """Slopes, overlaps and the separations of the rules, for the items of one phase."""
    errors, base, hardware, rules = [], data["base"], data["hardware"], data["base"]["rules"]
    items = [i for i in now.values() if i["hardware"] in hardware and i.get("zone") in base["zones"]]
    at = lambda i: (i["east_m"], i["north_m"])
    kind = lambda i: hardware[i["hardware"]]["kind"]
    def exempt(i, rule):
        why = i.get("exempt", {}).get(rule)
        if why is not None and not str(why).strip(): errors.append(f"phase {p} {i['name']}: exempt from '{rule}' without a reason")
        return bool(why)
    for i in items:
        w = f"phase {p} {i['name']}"; h = hardware[i["hardware"]]
        if not ground.on_map(*at(i)): errors.append(f"{w}: off the terrain"); continue
        _, slope, normal = stand(ground, i, h)
        limit = rules["slope"]["max_deg"][slope_class(h)]
        if slope > limit: errors.append(f"{w}: the ground slopes {slope:.1f} degrees, more than the {limit} allowed for {slope_class(h)}")
        tip, under = tip_deg(i["hardware"]), math.degrees(math.acos(max(-1.0, min(1.0, normal[1]))))
        if tip is not None and under > PHYSICS["stability"]["slope_share_of_tip"] * tip:
            errors.append(f"{w}: the ground under it slopes {under:.1f} degrees and the model would tip over at {tip:.0f}: "
                          f"more than the share of {PHYSICS['stability']['slope_share_of_tip']} that data/physics.json allows")
        zone = base["zones"][i["zone"]]
        if math.dist(at(i), (zone["east_m"], zone["north_m"])) > zone["radius_m"]:
            errors.append(f"{w}: stands outside its zone {i['zone']}")
    for n, a in enumerate(items):
        for b in items[n + 1:]:
            if a.get("on") == b["name"] or b.get("on") == a["name"]: continue
            need = footprint(hardware[a["hardware"]]) + footprint(hardware[b["hardware"]]) + rules["clearance"]["value_m"]
            if math.dist(at(a), at(b)) < need:
                errors.append(f"phase {p}: {a['name']} and {b['name']} are {math.dist(at(a), at(b)):.1f} m apart; their footprints need {need:.1f} m")
    for a in items:
        if a.get("on") and a["on"] not in now: errors.append(f"phase {p} {a['name']}: stands on '{a['on']}', which is not there")
        elif a.get("on") and math.dist(at(a), at(now[a["on"]])) > 1.0: errors.append(f"phase {p} {a['name']}: is not at the place of '{a['on']}' it stands on")

    landings = [i for i in items if kind(i) in LANDERS or kind(i) == "pad"]
    reactors = [i for i in items if i["hardware"] == rules["reactor_distance"]["hardware"]]
    protected = [i for i in items if i["zone"] in rules["landing_blast"]["protects_zones"]]
    for l in landings:
        if exempt(l, "landing_blast"): continue
        if l["zone"] in rules["landing_blast"]["protects_zones"]:
            errors.append(f"phase {p} {l['name']}: a landing place inside the zone {l['zone']}, which landings must keep away from"); continue
        for i in protected:
            if math.dist(at(l), at(i)) < rules["landing_blast"]["value_m"]:
                errors.append(f"phase {p}: landing place {l['name']} is {math.dist(at(l), at(i)):.0f} m from {i['name']}; the rule asks for {rules['landing_blast']['value_m']} m")
    target = rules["first_lander"]
    for i in items:
        if i["name"] == target["item"] and math.hypot(*at(i)) > target["value_m"]:
            errors.append(f"phase {p} {i['name']}: {math.hypot(*at(i)):.0f} m from the pin; NASA aims within {target['value_m']} m of its target")
    people = [i for i in items if i["zone"] in rules["reactor_distance"]["from_zones"] or kind(i) == "person"]
    for r in reactors:
        top = hardware[r["hardware"]]["height_m"]
        for i in people:
            if math.dist(at(r), at(i)) < rules["reactor_distance"]["value_m"]:
                errors.append(f"phase {p}: reactor {r['name']} is {math.dist(at(r), at(i)):.0f} m from {i['name']}; the rule asks for {rules['reactor_distance']['value_m']} m")
        for i in [i for i in items if i["zone"] in rules["reactor_hidden"]["from_zones"]]:
            rise = ground.blocked(at(i), at(r), rules["reactor_hidden"]["eye_m"], top)
            if rise < rules["reactor_hidden"]["value_m"]:
                errors.append(f"phase {p}: reactor {r['name']} is in sight of {i['name']} (the ground between rises {rise:.1f} m above the line of sight; the rule asks for {rules['reactor_hidden']['value_m']} m)")
    sun = rules["solar_horizon"]
    for i in [i for i in items if i["hardware"] == sun["hardware"]]:
        share = ground.open_horizon(*at(i), hardware[i["hardware"]]["height_m"] * sun["at_height_share"], sun["sun_deg"])
        if share < sun["value_share"]:
            errors.append(f"phase {p} {i['name']}: a Sun {sun['sun_deg']} degrees up is seen in {share:.0%} of directions; the rule asks for {sun['value_share']:.0%}")
    parking = rules["cargo_parking"]
    permanent = [i for i in items if i["zone"] in parking["protects_zones"]]
    for l in [i for i in items if kind(i) == "cargo-lander" or i.get("cargo")]:
        if exempt(l, "cargo_parking"): continue
        near = min(permanent, key=lambda i: math.dist(at(l), at(i)), default=None)
        if near and math.dist(at(l), at(near)) < parking["value_m"]:
            errors.append(f"phase {p}: cargo lander {l['name']} is parked {math.dist(at(l), at(near)):.0f} m from {near['name']}; the rule asks for {parking['value_m']} m")
    remote = rules["remote_regions"]
    for key, zone in base["zones"].items():
        if not zone.get("remote"): continue
        if math.hypot(zone["east_m"], zone["north_m"]) < remote["value_m"]:
            errors.append(f"phase {p}: remote region {key} is {math.hypot(zone['east_m'], zone['north_m']):.0f} m from the pin; the rule asks for {remote['value_m']} m")
        inside = [i for i in items if i["zone"] == key]
        if inside and not any(i["hardware"] == remote["power_hardware"] for i in inside):
            errors.append(f"phase {p}: remote region {key} holds {len(inside)} items and no power of its own")
    shade = rules["lander_shadow"]
    for t in [i for i in items if i["hardware"] == shade["hardware"]]:
        for l in [i for i in items if kind(i) in LANDERS]:
            top = hardware[l["hardware"]]["height_m"]; reach = top / math.tan(math.radians(shade["sun_deg"]))
            if math.dist(at(t), at(l)) < reach and ground.y(*at(l)) + top > ground.y(*at(t)):
                errors.append(f"phase {p}: the shadow of {l['name']} ({reach:.0f} m long) can reach the solar tower {t['name']}, {math.dist(at(t), at(l)):.0f} m away")
    radio = rules["radio_sight"]
    for t in [i for i in items if i["hardware"] == radio["hardware"]]:
        for i in [i for i in items if i["zone"] in radio["to_zones"] and i is not t]:
            if math.dist(at(t), at(i)) > radio["range_m"]: errors.append(f"phase {p}: {i['name']} is beyond the {radio['range_m']} m range of {t['name']}")
            elif math.dist(at(t), at(i)) > 50 and ground.blocked(at(t), at(i), hardware[t["hardware"]]["height_m"], radio["eye_m"]) > 0:
                errors.append(f"phase {p}: {i['name']} is out of sight of the radio tower {t['name']}")
    return errors

# ---------------------------------------------------------------- self-test
def self_test():
    """Break a copy of the layout in known ways; each must be reported."""
    good = load(); ground = Ground(good["sites"][good["base"]["site"]])
    if check(good, ground): print("FAIL the layout itself has faults; run without --self-test"); return False
    def item(data, name):
        return next(i for ph in data["base"]["phases"] for i in ph["adds"] if i["name"] == name)
    def named(data, hw, zone=None):
        return next(i for ph in data["base"]["phases"] for i in ph["adds"] if i["hardware"] == hw and zone in (None, i["zone"]))
    def steepest(data):
        z = data["base"]["zones"]["Habitation"]; best = (0, 0, 0)
        for e in range(-1500, 1501, 50):
            for n in range(-1500, 1501, 50):
                s = ground.plane(e, n, 30.0)[0]
                if s > best[0]: best = (s, e, n)
        return best
    def broken(what, change, expect):
        data = copy.deepcopy(good); change(data)
        parts = expect if isinstance(expect, tuple) else (expect,)      # every part must be in one message
        hit = any(all(x in e for x in parts) for e in check(data, ground))
        print("PASS caught:" if hit else "FAIL missed:", what); return hit
    hab = good["base"]["zones"]["Habitation"]
    def person_on_slope(d):
        s, e, n = steepest(d); i = named(d, "astronaut"); i.update(east_m=e, north_m=n); d["base"]["zones"]["Habitation"]["radius_m"] = 5000
    def to_steep(d):
        s, e, n = steepest(d); i = named(d, "habitat-us"); i.update(east_m=e, north_m=n); d["base"]["zones"]["Habitation"]["radius_m"] = 5000
    def lander_at_base(d):
        i = named(d, "starship-hls"); i.update(east_m=hab["east_m"] + 200, north_m=hab["north_m"] + 200)
    def reactor_at_base(d):
        i = named(d, "lunar-reactor-1"); i.update(east_m=hab["east_m"] + 300, north_m=hab["north_m"])
    def reactor_in_sight(d):
        d["base"]["rules"]["reactor_hidden"]["eye_m"] = 400.0       # as if people stood on a 400 m mast: nothing hides the reactor
    def overlap(d):
        a, b = named(d, "habitat-us"), named(d, "habitat-mph"); b.update(east_m=a["east_m"] + 2, north_m=a["north_m"])
    def drop(d): d["base"]["phases"][0]["adds"] = [i for i in d["base"]["phases"][0]["adds"] if i["hardware"] != "viper"]
    def extra(d):
        i = copy.deepcopy(named(d, "moonfall-drone")); i.update(name="DroneFive", east_m=i["east_m"] + 15); d["base"]["phases"][0]["adds"].append(i)
    def unknown(d): named(d, "viper")["hardware"] = "no-such-rover"
    def early(d):
        i = named(d, "habitat-mph")
        for ph in d["base"]["phases"]: ph["adds"] = [x for x in ph["adds"] if x is not i]
        d["base"]["phases"][0]["adds"].append(i)
    results = [
        broken("a habitat on the steepest ground nearby", to_steep, "the ground slopes"),
        broken("an astronaut on ground they would fall over on", person_on_slope, "would tip over at"),
        broken("a crew lander 280 m from the habitats", lander_at_base, "landing place"),
        broken("the reactor 300 m from the habitats", reactor_at_base, ("reactor", " m from ", "the rule asks for")),
        broken("a reactor that people can see", reactor_in_sight, "is in sight of"),
        broken("two habitats in the same place", overlap, "their footprints need"),
        broken("a phase without the VIPER rover NASA lists", drop, "the scene has 0"),
        broken("five drones where NASA says four", extra, "data/phases.json says 4, the scene has 5"),
        broken("hardware that is in no file", unknown, "is not in data/hardware/"),
        broken("an item without sources", lambda d: named(d, "viper").update(sources=[]), "no sources"),
        broken("a made-up source", lambda d: named(d, "viper").update(sources=["made-up"]), "is not in data/references/"),
        broken("a position not marked as assumed", lambda d: named(d, "viper").update(assumed=[]), "'assumed' must name the position"),
        broken("a number NASA does not give, not marked as assumed", lambda d: named(d, "solar-station").update(assumed=["position"]), "'assumed' must name the count"),
        broken("removing something that is not there", lambda d: d["base"]["phases"][1]["removes"].append({"name": "Nobody", "why": "test"}), "which is not there"),
        broken("a mission that goes elsewhere", lambda d: named(d, "viper").update({"from": {"mission": "moon-base-2"}}), "not to this site"),
        broken("Endurance 400 m from its target", lambda d: item(d, d["base"]["rules"]["first_lander"]["item"]).update(east_m=400, north_m=0) or d["base"]["zones"]["Habitation"].update(radius_m=5000), "NASA aims within"),
        broken("a cargo lander parked 1.5 km from the habitats", lambda d: [i.update(east_m=350, north_m=1500, zone="LandingZone") for ph in d["base"]["phases"] for i in ph["adds"] if i["name"] == "CargoBlueMoon"], "cargo lander CargoBlueMoon is parked"),
        broken("a remote region 1 km from the pin", lambda d: d["base"]["zones"]["RemoteSouth"].update(east_m=0, north_m=-1000), "remote region RemoteSouth is"),
        broken("a remote region without power of its own", lambda d: d["base"]["phases"][1].update(adds=[i for i in d["base"]["phases"][1]["adds"] if i["name"] != "SouthPower"]), "no power of its own"),
        broken("a solar tower in a lander's shadow", lambda d: item(d, "RidgeTopPower").update(east_m=3430), "can reach the solar tower"),
        broken("a habitat standing two phases before its mission", early, "later than this one"),
        broken("a landing pad of Phase 2 said to come with Phase 3", lambda d: named(d, "landing-pad").update({"from": {"delivers": 3}}), "is said to come with phase 3"),
        broken("leaving out a lander that NASA sends to this site", lambda d: d["base"]["phases"][0]["not_drawn"].append({"hardware": "blue-moon-mk1", "why": "test", "sources": ["nasa-moonbase-phases"], "missions": []}), "so it must be drawn"),
    ]
    return all(results)

def table(data, ground):
    base, hardware = data["base"], data["hardware"]
    last = base["phases"][-1]["id"]
    print(f"{'phase':5} {'zone':12} {'name':28} {'hardware':22} {'east':>7} {'north':>7} {'height':>8} {'slope':>6}")
    everything = {}
    for ph in base["phases"]:
        for i in ph["adds"]: everything[i["name"]] = dict(i, phase=ph["id"])
    for i in everything.values():
        (x, y, z), slope, _ = stand(ground, i, hardware[i["hardware"]])
        print(f"{i['phase']:<5} {i['zone']:12} {i['name']:28} {i['hardware']:22} {i['east_m']:7.0f} {i['north_m']:7.0f} {y:8.1f} {slope:6.1f}")
    for ph in base["phases"]:
        print(f"phase {ph['id']}: {len(present(base, ph['id']))} items stand in the scene; not drawn: {', '.join(n['hardware'] for n in ph.get('not_drawn', [])) or 'nothing'}")

if __name__ == "__main__":
    if "--self-test" in sys.argv: sys.exit(0 if self_test() else 1)
    data = load(); ground = Ground(data["sites"][data["base"]["site"]])
    if "--table" in sys.argv: table(data, ground)
    errors = check(data, ground)
    for e in errors: print("ERROR:", e)
    n = {ph["id"]: len(present(data["base"], ph["id"])) for ph in data["base"]["phases"]}
    print("base layout: " + ", ".join(f"phase {p}: {c} items" for p, c in n.items()) + f"; {len(data['base']['rules'])} rules; {len(errors)} errors")
    sys.exit(1 if errors else 0)
