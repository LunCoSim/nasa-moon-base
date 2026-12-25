"""The base on the Shackleton Connecting Ridge at each of the plan's three phases.

Nothing here holds a position, a count or a date: data/base.json says what
stands where in each phase, why, and with which cameras; data/sites.json has the
pin; the terrain, the anchor on the Moon and the sky come from build/sites.py.
tools/check_base.py checks the layout against the terrain and the plan, and
this builder places every item with the checker's own functions, so that the
scene and the check cannot disagree. docs/BASE.md explains the rules.

A scene:

    /World                          the ridge terrain, the Sun, the date
    /World/Base                     moonbase:phase, moonbase:site
    /World/Base/<Zone>/<Name>       one item: a reference to sim/components/<hardware>.usda,
                                    with moonbase:hardware, moonbase:phase (the phase that brought it),
                                    moonbase:zone and moonbase:from
    /World/Markings                 rings and routes on the ground; illustrative
    /World/<Camera>                 Overview, one per zone, Ground: the same in all three scenes
"""
import math, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import check_base as cb                                                    # noqa: E402
from build import sites                                                    # noqa: E402
from build.usd import Mesh, emissive, layer, looks, num, prim, vec, xform  # noqa: E402
from build import physics                                                  # noqa: E402

SCENES = "sim/scenes"

def data():
    d = cb.load()
    return d, cb.Ground(d["sites"][d["base"]["site"]])

# ---------------------------------------------------------------- placing
def turn(normal, heading):
    """The rotateXYZ angles, in degrees, of something that stands on ground with this upward
    normal and faces `heading` degrees clockwise from north. Models face -Z, which is north."""
    a = math.radians(-heading); c, s = math.cos(a), math.sin(a)
    yaw = [[c, 0, s], [0, 1, 0], [-s, 0, c]]
    nx, ny, nz = normal
    ax, az = nz, -nx                                  # the axis that tips +Y onto the normal: Y x normal
    k = math.hypot(ax, az)
    if k < 1e-9: tilt = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    else:
        ax, az = ax / k, az / k; t = math.acos(max(-1.0, min(1.0, ny))); ct, st = math.cos(t), math.sin(t)
        tilt = [[ct + ax * ax * (1 - ct), -az * st, ax * az * (1 - ct)],
                [az * st, ct, -ax * st],
                [az * ax * (1 - ct), ax * st, ct + az * az * (1 - ct)]]
    r = [[sum(tilt[i][k] * yaw[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    ry = -math.asin(max(-1.0, min(1.0, r[2][0])))
    return tuple(math.degrees(v) for v in (math.atan2(r[2][1], r[2][2]), ry, math.atan2(r[1][0], r[0][0])))

def text(value):
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'

def item_prim(item, hardware, ground, lift=0.0, up="../", ghost=False):
    (x, y, z), _, normal = cb.stand(ground, item, hardware)
    origin = item.get("from", {})
    came = origin.get("mission", f"phase {origin['delivers']} of the plan" if "delivers" in origin else origin.get("also", ""))
    body = (f"custom string moonbase:hardware = {text(item['hardware'])}\n"
            f"custom int moonbase:phase = {item['phase']}\n"
            f"custom string moonbase:zone = {text(item['zone'])}\n"
            f"custom string moonbase:from = {text(', '.join(came) if isinstance(came, list) else came)}\n"
            f"custom string moonbase:assumed = {text(', '.join(item['assumed']))}\n"
            f"custom string moonbase:note = {text(item.get('note', ''))}\n"
            + xform(t=(x, y + physics.drop() + lift, z), r=turn(normal, item.get("heading_deg", 0.0))))
    if lift: body += "bool physics:rigidBodyEnabled = false\n"                       # a fault for a test: it hangs where it was lifted to
    if ghost: body += 'over "Collision" (\n    active = false\n)\n{\n}\n'            # a fault for a test: nothing of it collides
    return prim("Xform", item["name"], body, refs=f"@{up}components/{item['hardware']}.usda@")

def items(d, ground, phase, lifted=None, without=(), up="../", ghosts=()):
    """/World/Base of a phase. `lifted` {name: metres}, `without` and `ghosts` (names whose collision is
    switched off) put faults in on purpose, for the tests."""
    base, now, lifted = d["base"], cb.present(d["base"], phase), lifted or {}
    zones = ""
    for key in base["zones"]:
        inside = "".join(item_prim(i, d["hardware"][i["hardware"]], ground, lifted.get(i["name"], 0.0), up, i["name"] in ghosts)
                         for i in now.values() if i["zone"] == key and i["name"] not in without)
        if inside: zones += prim("Xform", key, f"custom string moonbase:what = {text(base['zones'][key]['what'])}\n" + inside)
    return prim("Xform", "Base", f"custom int moonbase:phase = {phase}\ncustom string moonbase:site = {text(base['site'])}\n" + zones)

# ---------------------------------------------------------------- markings and cameras
def ribbon(ground, points, width, lift):
    """A strip lying on the ground along a line of (east, north) points."""
    m = Mesh(); rows = []
    for k, (e, n) in enumerate(points):
        a, b = points[max(k - 1, 0)], points[min(k + 1, len(points) - 1)]
        de, dn = b[0] - a[0], b[1] - a[1]; q = math.hypot(de, dn) or 1.0
        side = (dn / q * width / 2, -de / q * width / 2)
        rows.append([ground.scene(e + f * side[0], n + f * side[1]) for f in (-1, 1)])
    pts = [(x, y + lift, z) for row in rows for (x, y, z) in row]
    m.add(pts, [[2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2] for k in range(len(rows) - 1)])
    return m

def markings(base, ground, phase):
    """Rings and lines, each from the phase in which its zones hold something."""
    mk, zones = base["markings"], base["zones"]; out = ""
    used = {i["zone"] for i in cb.present(base, phase).values()}
    centre = lambda key: (zones[key]["east_m"], zones[key]["north_m"])
    for ring in mk["rings"]:                          # a zone's name, or {"zone", "width_m"} for a ring to be seen from far above
        key, width = (ring, mk["width_m"]) if isinstance(ring, str) else (ring["zone"], ring["width_m"])
        if key not in used: continue
        (e, n), r = centre(key), zones[key]["radius_m"]; steps = max(24, int(2 * math.pi * r / mk["step_m"]))
        circle = [(e + r * math.sin(2 * math.pi * k / steps), n + r * math.cos(2 * math.pi * k / steps)) for k in range(steps + 1)]
        out += ribbon(ground, circle, width, mk["lift_m"]).usd(f"Ring{key}", "/World/Markings/Looks/Line")
    for route in mk["routes"]:
        if not {route["from"], route["to"]} <= used: continue
        a, b = centre(route["from"]), centre(route["to"]); d = math.dist(a, b); t0, t1 = route.get("trim_m", (0, 0))   # a line may stop short of its ends
        a, b = tuple(a[k] + (b[k] - a[k]) * t0 / d for k in (0, 1)), tuple(b[k] - (b[k] - a[k]) * t1 / d for k in (0, 1))
        steps = max(2, int(math.dist(a, b) / mk["step_m"]))
        line = [(a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps) for k in range(steps + 1)]
        out += ribbon(ground, line, route.get("width_m", mk["width_m"]), mk["lift_m"]).usd(route["name"], "/World/Markings/Looks/Line")
    return prim("Xform", "Markings", 'custom string moonbase:note = "Rings round zones and straight lines between them. Illustrative: they are not in NASA\'s plan and are not roads."\n'
                + looks("/World/Markings", emissive("Line", mk["colour"], mk["glow"])) + out)

def cameras(base, ground):
    def one(name, c, avatar=False):
        ex, ey, ez = ground.scene(c["east_m"], c["north_m"]); lx, ly, lz = ground.scene(c["look"]["east_m"], c["look"]["north_m"])
        return sites.camera(name, (ex, ey + c["above_m"], ez), look=(lx, ly + c["look"]["above_m"], lz), focal=c["focal_mm"],
                            far=2.0e6, near=0.3 if c["above_m"] < 10 else 1.0, avatar=avatar)
    views = {k: v for k, v in base["cameras"].items() if not k.startswith("_")}
    return one("Avatar", views[base["cameras"]["_start"]], True) + "".join(one(k, v) for k, v in views.items())

# ---------------------------------------------------------------- scenes
def world(d, ground, phase, doc, extra="", **faults):
    base, t = d["base"], sites.RIDGE
    when = sites.anchor(t.lat, t.lon).replace(sites.epoch(), f"double lunco:time:epochJd = {base['epoch']['jd_tdb']!r}\n")
    body = (when + sites.sky("pole") + t.usd("/World", collide=True) + items(d, ground, phase, **faults)
            + markings(base, ground, phase) + cameras(base, ground) + drivable(drives(d, phase, faults.get("without", ()))) + extra)
    return layer("World", prim("Xform", "World", body, sites.anchor_api()), doc)

def drivable(listed):
    """/World/Drivable: the vehicles of a scene that a person can drive, [(prim path, name)], for the panel's
    buttons. Nothing when there is none."""
    if not listed: return ""
    return prim("Scope", "Drivable", f"custom string moonbase:vehicles = {text(','.join(p for p, _ in listed))}\n"
                                     f"custom string moonbase:names = {text('|'.join(n for _, n in listed))}\n")

def drives(d, phase, without=()):
    """The items of a phase whose component is a vehicle: [(prim path, name)]."""
    from build import tests
    own = {r["id"] for r, where in tests.vehicles() if where.startswith("sim/components/") and "/drivable/" not in where}
    now = [i for i in cb.present(d["base"], phase).values() if i["hardware"] in own and i["name"] not in without]
    count = {}
    for i in now: count[i["hardware"]] = count.get(i["hardware"], 0) + 1
    out, seen = [], {}
    for i in now:
        seen[i["hardware"]] = seen.get(i["hardware"], 0) + 1
        name = d["hardware"][i["hardware"]]["name"] + (f" {seen[i['hardware']]}" if count[i["hardware"]] > 1 else "")
        out.append((f"/World/Base/{i['zone']}/{i['name']}", name))
    return out

def panel(path):
    """The twin's panel, when its builder is there."""
    try:
        from build import panel as p
        return p.program(path)
    except Exception:                                   # the panel is another agent's; a scene without it still works
        return ""

def phase_scene(phase):
    def make():
        d, ground = data(); plan = d["phases"][phase]; path = f"{SCENES}/base_phase{phase}.usda"
        return world(d, ground, phase, f"The base on the Shackleton Connecting Ridge in Phase {phase} of NASA's Moon Base plan, "
                     f"{plan['from']} to {plan['to']}: {plan['name']}. The layout is the study's, not NASA's (docs/BASE.md).", panel(path))
    return make

def broken(kind):
    """A Phase 1 scene with one fault put in on purpose; which item is in data/base.json, 'tests'.
    The scene names the faults the check must find in /World/ExpectedFault."""
    def make():
        d, ground = data(); t = d["base"]["tests"]
        if kind == "floating":
            name, lift = t["floating"]["item"], t["floating"]["lift_m"]
            faults, found, what = {"lifted": {name: lift}}, [f"floating:{name}"], f"{name} floats {lift} m above the ground"
        else:
            name = t["missing"]; hw = cb.present(d["base"], 1)[name]["hardware"]
            faults, found, what = {"without": (name,)}, [f"count:{hw}", f"missing:{name}"], f"{name} is missing"
        mark = prim("Scope", "ExpectedFault", f"custom string moonbase:faults = {text(','.join(found))}\n")
        return world(d, ground, 1, f"Test with a fault put in on purpose: {what}. The check must find it.",
                     sites.observer("base_items.rhai") + mark, up="../../", **faults)
    return make

def settle_observer():
    """The settle test's script and its set-up, under /World/Verification."""
    return prim("Scope", "Verification", physics.settle_setup(["/World/Base"]) + prim("Scope", "Observer",
        'uniform token info:implementationSource = "sourceAsset"\nuniform asset info:sourceAsset = @../../scripts/tests/settle.rhai@\n', ["LunCoProgramAPI"]))

def settle_scene(phase):
    """The base of a phase with the settle test: every body must come to rest where it was set down."""
    def make():
        return layer("World", prim("Xform", "World", settle_observer(), refs=f"@../base_phase{phase}.usda@"),
                     f"Test: every body of the Phase {phase} base comes to rest on the terrain where the data puts it.")
    return make

def falls_through():
    """A Phase 1 scene in which one item's collision is switched off on purpose: it must be found to fall."""
    d, ground = data(); name = d["base"]["tests"]["falls_through"]["item"]
    extra = (settle_observer() + prim("Scope", "ExpectedFault", f"custom string moonbase:faults = {text('fell:' + name)}\n"))
    return world(d, ground, 1, f"Test with a fault put in on purpose: nothing of {name} collides, so it falls through the ground. The settle test must find it.",
                 extra, up="../../", ghosts=(name,))

def yard():
    """sim/scenes/drive.usda: the wheeled vehicles in a row on level ground of the ridge, to be driven."""
    from build import tests
    from build.hardware_surface import camel
    d, ground = data(); y = d["base"]["drive_yard"]; g = ""; listed = []
    for n, (record, where) in enumerate(tests.vehicles()):
        item = {"east_m": y["east_m"] + n * y["step"]["east_m"], "north_m": y["north_m"] + n * y["step"]["north_m"]}
        (x, h, z), _, normal = cb.stand(ground, item, record)
        listed.append((f"/World/Vehicles/{camel(record['id'])}", record["name"]))
        g += prim("Xform", camel(record["id"]), f"custom string moonbase:hardware = {text(record['id'])}\ncustom string moonbase:label = {text(record['name'])}\n"
                  + xform(t=(x, h + physics.drop(), z), r=turn(normal, y["heading_deg"])), refs=f"@../{where[len('sim/'):]}@</{camel(record['id'])}>")
    t = sites.RIDGE
    when = sites.anchor(t.lat, t.lon).replace(sites.epoch(), f"double lunco:time:epochJd = {d['base']['epoch']['jd_tdb']!r}\n")
    views = {"cameras": dict(y["cameras"], _start="Yard")}
    body = when + sites.sky("pole") + t.usd("/World", collide=True) + prim("Xform", "Vehicles", g) + cameras(views, ground) + drivable(listed) + panel("sim/scenes/drive.usda")
    return layer("World", prim("Xform", "World", body, sites.anchor_api()),
                 "The wheeled vehicles of the Moon Base plan on level ground of the Connecting Ridge, each one drivable. Generated by tools/build/base.py.")

LAYERS = {f"{SCENES}/base_phase{p}.usda": phase_scene(p) for p in (1, 2, 3)}
LAYERS[f"{SCENES}/drive.usda"] = yard
LAYERS.update({f"{SCENES}/tests/base_phase{p}.usda": sites.test_scene(f"base_phase{p}.usda", "base_items.rhai",
               f"Test: the Phase {p} base holds what data/base.json lists, each item on the ground, and keeps what the phase before had.") for p in (1, 2, 3)})
LAYERS.update({f"{SCENES}/tests/settle_phase{p}.usda": settle_scene(p) for p in (1, 2, 3)})
LAYERS[f"{SCENES}/tests/settle_falls_through.usda"] = falls_through
LAYERS[f"{SCENES}/tests/base_floating.usda"] = broken("floating")
LAYERS[f"{SCENES}/tests/base_missing.usda"] = broken("missing")
