#!/usr/bin/env python3
"""The panel: years, missions, phases and views beside the 3D scene.

    python3 tools/build/panel.py               write ui/panel_index.json
    python3 tools/build/panel.py --api 4184    also save the panel's own scenes through a running LunCoSim
    python3 tools/build/panel.py --check       exit 1 when ui/panel_index.json is out of date

The panel (sim/scripts/panel.rhai, ui/panel*.html) reads data/missions.json,
sites.json, agencies.json and phases.json itself, each time a scene opens. Two
things a script cannot do are done here and written to ui/panel_index.json:

  - number the sources as docs/REFERENCES.md does (a script cannot list the
    files of data/references/);
  - collect the names of the hardware from data/hardware/*.json;
  - take the colours of the pins that belong to no country from sites.py.

For other builders: `program(layer)` returns the USD text that gives a scene
the panel. See docs/PANEL.md.
"""
import argparse, glob, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import make_references                                                    # noqa: E402
from build.usd import Sim, emissive, indent, layer, looks, prim, surface, vec, xform   # noqa: E402

INDEX = "ui/panel_index.json"
# The panel reads these whole; a LunCoSim script may hold 64 KiB of text in one value.
READ_BY_THE_PANEL = ("data/missions.json", "data/sites.json", "data/agencies.json", "data/phases.json", INDEX)
TEXT_LIMIT = 65536
SCRIPT = "sim/scripts/panel.rhai"
# The legend's entries for pins that take no country's colour. The colours and the
# words are those tools/build/sites.py draws with (its PIN_STYLE); the values here
# are used only when that module cannot be read, and for this module's own plain pins.
KIND_COLORS = {"base": (0.1, 0.95, 0.95), "candidate": (0.76, 0.6, 0.42), "feature": (0.5, 0.5, 0.5)}
KIND_NAMES = {"base": "Moon Base site", "candidate": "Candidate landing region", "feature": "Crater or mountain, for orientation"}

def read(path):
    return json.loads((ROOT / path).read_text())

def reference_numbers():
    """{key: number} as docs/REFERENCES.md numbers them: the order of tools/make_references.py."""
    if hasattr(make_references, "numbers"):
        return make_references.numbers()
    order = lambda p: list(make_references.TITLES).index(Path(p).stem) if Path(p).stem in make_references.TITLES else 99
    out = {}
    for f in sorted(glob.glob(str(ROOT / "data" / "references" / "*.json")), key=order):
        for key in json.load(open(f)):
            out[key] = len(out) + 1
    return out

def cited(node, out):
    """Every key under a "sources" field, anywhere in a file's data."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "sources" and isinstance(v, list): out.update(x for x in v if isinstance(x, str))
            else: cited(v, out)
    elif isinstance(node, list):
        for v in node: cited(v, out)
    return out

def references():
    """The sources the panel can show (those of the missions and the phases), each with its number."""
    numbers, out, shown = reference_numbers(), {}, set()
    for f in ("data/missions.json", "data/phases.json"): cited(read(f), shown)
    for f in glob.glob(str(ROOT / "data" / "references" / "*.json")):
        for key, r in json.load(open(f)).items():
            if key in shown: out[key] = {"n": numbers[key], "publisher": r["publisher"], "title": r["title"]}
    return dict(sorted(out.items(), key=lambda kv: kv[1]["n"]))

def kinds():
    """Legend rows for pins that are not in a country's colour: [{id, name, color}], as sites.py draws them."""
    try:
        from build import sites
        return [{"id": k, "name": v[0], "color": list(v[1])} for k, v in sites.PIN_STYLE.items()]
    except Exception:
        return [{"id": k, "name": KIND_NAMES[k], "color": list(KIND_COLORS[k])} for k in KIND_NAMES]

def index():
    hardware = {}
    for f in sorted(glob.glob(str(ROOT / "data" / "hardware" / "*.json"))):
        for h in json.load(open(f))["hardware"]:
            hardware[h["id"]] = h["name"]
    return {
        "generated": "Made by tools/build/panel.py. Do not edit.",
        "references": references(),
        "hardware": hardware,
        "kinds": kinds(),
    }

def index_text():
    return json.dumps(index(), indent=1, ensure_ascii=False) + "\n"

# How far from a pin the camera stops, and how steeply it looks down, on each map:
# (distance in metres, pitch in degrees). Chosen by eye for the size of the pins;
# a view, not a fact about the Moon. On the globe the camera looks straight down.
SOUTH_POLE_VIEW = (90000.0, -40.0)
MOON_VIEW = (1200000.0, None)

def moon_radius():
    """The radius of the globe of sim/scenes/moon.usda, from the builder that makes it."""
    from build import sites
    return sites.RADIUS_M

def scene_view(layer_path):
    """How the camera goes to a pin in a scene, when its builder does not say."""
    if layer_path == "sim/scenes/south_pole.usda":
        return {"pin_distance_m": SOUTH_POLE_VIEW[0], "pin_pitch_deg": SOUTH_POLE_VIEW[1]}
    if layer_path == "sim/scenes/moon.usda":
        return {"pin_distance_m": MOON_VIEW[0], "globe_radius_m": moon_radius()}
    return {}

# ---------------------------------------------------------------- for scene builders
def pin_name(site_id):
    """The prim name of a site's pin under /World/Pins."""
    return site_id.replace("-", "_")

def program(layer_path, name="Panel", pin_distance_m=None, pin_pitch_deg=None, globe_radius_m=None, test_missions=False):
    """USD text of the prim that runs the panel in a scene: paste it inside the scene's root prim.

    For the south pole map and the whole Moon the three numbers below are already
    known here (scene_view), so `program("sim/scenes/moon.usda")` is enough.

    layer_path       the scene's path in the twin, such as "sim/scenes/moon.usda"; it
                     decides how the prim names the script (a path relative to the layer).
    pin_distance_m   how far the camera stops from a pin when a mission is chosen
                     (default: 12 000 m).
    pin_pitch_deg    how steeply it looks down at the pin (default: -35).
    globe_radius_m   for a scene that is a globe whose top touches the scene's origin,
                     as the whole Moon is built: its radius. The camera then looks
                     straight down on the pin, on whichever side of the globe it is,
                     and pin_pitch_deg is not used.
    test_missions    read sim/scenes/tests/panel_bad_missions.json instead of
                     data/missions.json; only for the test of a broken site id.
    """
    known = scene_view(layer_path)
    if pin_distance_m is None: pin_distance_m = known.get("pin_distance_m")
    if pin_pitch_deg is None: pin_pitch_deg = known.get("pin_pitch_deg")
    if globe_radius_m is None: globe_radius_m = known.get("globe_radius_m")
    up = "../" * (len(Path(layer_path).parts) - 1)
    body = ('uniform token info:implementationSource = "sourceAsset"\n'
            f"uniform asset info:sourceAsset = @{up}{SCRIPT}@\n"
            "uniform bool lunco:program:realtimeSafe = false\n")
    if pin_distance_m is not None: body += f"custom double lunco:param:pin_distance_m = {float(pin_distance_m)}\n"
    if pin_pitch_deg is not None: body += f"custom double lunco:param:pin_pitch_deg = {float(pin_pitch_deg)}\n"
    if globe_radius_m is not None: body += f"custom double lunco:param:globe_radius_m = {float(globe_radius_m)}\n"
    if test_missions: body += "custom double lunco:param:test_missions = 1\n"
    return prim("Scope", name, body, ["LunCoProgramAPI"])

# ---------------------------------------------------------------- the panel's own scenes
DEV_PINS = ("shackleton-connecting-ridge", "mons-mouton", "change-7-site", "connecting-ridge-lupex", "haworth-rim-ipex", "haworth-region", "shackleton-crater")

def pin_color(site, missions, agencies):
    """Group colour of the first organisation of the first mission to the site; else the colour of its kind."""
    if site["kind"] in KIND_COLORS: return KIND_COLORS[site["kind"]]
    for m in missions:
        if m["site"] == site["id"]:
            return agencies["groups"][agencies["agencies"][m["who"][0]]["group"]]["color"]
    return KIND_COLORS["feature"]

def pins(ids, spacing=400.0):
    """A row of plain pins at /World/Pins/<name>, for trying the panel without the maps."""
    sites = {s["id"]: s for s in read("data/sites.json")["sites"]}
    missions, agencies = read("data/missions.json")["missions"], read("data/agencies.json")
    mats, body = [], ""
    for i, sid in enumerate(ids):
        name = pin_name(sid)
        mats.append(emissive(name, pin_color(sites[sid], missions, agencies), 2.0))
        x = (i - (len(ids) - 1) / 2) * spacing
        body += prim("Xform", name, f'custom string plan:site = "{sid}"\n' + xform((x, 0, 0))
                     + prim("Cylinder", "Stem", f"double height = 120\ndouble radius = 6\ntoken axis = \"Y\"\n" + xform((0, 60, 0)) + f"rel material:binding = </World/Looks/{name}>\n", ["MaterialBindingAPI"])
                     + prim("Sphere", "Head", f"double radius = 30\n" + xform((0, 140, 0)) + f"rel material:binding = </World/Looks/{name}>\n", ["MaterialBindingAPI"]))
    return prim("Scope", "Pins", body), mats

def plain_scene(layer_path, doc, extra="", test_missions=False):
    """A grey ground, a light, a camera, seven pins and the panel."""
    pin_text, mats = pins(DEV_PINS)
    body = prim("DistantLight", "Sun", "double3 xformOp:rotateXYZ = (-35, 40, 0)\nuniform token[] xformOpOrder = [\"xformOp:rotateXYZ\"]\n", refs="@lunco://lighting/sun.usda@</Sun>")
    body += prim("DomeLight", "SkyLight", "float inputs:intensity = 15000\ncolor3f inputs:color = (0.7, 0.75, 0.9)\n")
    body += prim("Cube", "Ground", "double size = 1\n" + xform((0, -5, 0), s=(6000, 10, 6000)) + "rel material:binding = </World/Looks/Regolith>\n", ["MaterialBindingAPI"])
    body += pin_text
    body += prim("Camera", "Avatar", "uniform bool lunco:avatar = true\ndouble3 lunco:cameraLookAt = (0, 60, 0)\nfloat focalLength = 24\nfloat2 clippingRange = (1, 1000000)\n" + xform((0, 900, 2600)), ["LunCoCameraAPI", "LunCoAvatarAPI"], refs="@lunco://components/cameras/lunar_surface_camera.usda@</LunarSurfaceCamera>")
    body += program(layer_path, pin_distance_m=900, test_missions=test_missions) + extra
    body += looks("/World", surface("Regolith", (0.32, 0.32, 0.33), rough=0.95), *mats)
    return layer("World", prim("Xform", "World", body), doc)

def observer(layer_path, script):
    up = "../" * (len(Path(layer_path).parts) - 1)
    return prim("Scope", "Verification", prim("Scope", "Observer", 'uniform token info:implementationSource = "sourceAsset"\n'
        f"uniform asset info:sourceAsset = @{up}sim/scripts/tests/{script}.rhai@\n", ["LunCoProgramAPI"]))

def on_scene(layer_path, scene, doc):
    """A scene of another builder with the panel added to it, for trying the panel on the real maps."""
    up = "../" * (len(Path(layer_path).parts) - 1)
    return layer("World", prim("Xform", "World", program(layer_path, **scene_view(scene)), refs=f"@{up}{scene}@</World>"), doc)

BAD_DATA = "sim/scenes/tests/panel_bad_missions.json"

def bad_missions():
    """The real missions with one more, whose site is in no file: the panel must say so."""
    data = read("data/missions.json")
    extra = dict(data["missions"][0], id="test-unknown-site", name="Test mission to a place that is in no file", site="no-such-site", year=2027, date="2027", status="planned")
    return json.dumps({"generated": "Made by tools/build/panel.py for the test PanelReportsUnknownSite. Do not edit.", "missions": data["missions"] + [extra]}, indent=1, ensure_ascii=False) + "\n"

LAYERS = {
    "sim/scenes/panel_dev.usda": lambda: plain_scene("sim/scenes/panel_dev.usda", "A plain ground with seven pins, for working on the panel without the maps."),
    "sim/scenes/tests/panel_years.usda": lambda: plain_scene("sim/scenes/tests/panel_years.usda", "Test: choosing a year lists that year's missions and hides the pins of later years.", observer("sim/scenes/tests/panel_years.usda", "panel_years")),
    "sim/scenes/tests/panel_unknown_site.usda": lambda: plain_scene("sim/scenes/tests/panel_unknown_site.usda", "Test: a mission whose site is in no file is reported.", observer("sim/scenes/tests/panel_unknown_site.usda", "panel_unknown_site"), test_missions=True),
    "sim/scenes/tests/panel_on_south_pole.usda": lambda: on_scene("sim/scenes/tests/panel_on_south_pole.usda", "sim/scenes/south_pole.usda", "The south pole map with the panel added, for trying the panel on the real pins."),
    "sim/scenes/tests/panel_on_moon.usda": lambda: on_scene("sim/scenes/tests/panel_on_moon.usda", "sim/scenes/moon.usda", "The whole Moon with the panel added, for trying the panel on the real pins."),
}
FILES = {INDEX: index_text, BAD_DATA: bad_missions}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--api", type=int, help="port of a running LunCoSim: also save the panel's scenes")
    ap.add_argument("--check", action="store_true", help="exit 1 when a generated file is out of date")
    ap.add_argument("--print", dest="show", help="show one layer or file")
    a = ap.parse_args()
    if a.show:
        both = {**LAYERS, **FILES}
        print(both[next(k for k in both if a.show in k)]()); sys.exit()
    stale = [p for p, make in FILES.items() if not (ROOT / p).exists() or (ROOT / p).read_text() != make()]
    if a.check:
        for p in stale: print(f"{p} is out of date: run python3 tools/build/panel.py")
        sys.exit(1 if stale else 0)
    for p in READ_BY_THE_PANEL:
        size = (ROOT / p).stat().st_size
        if size > TEXT_LIMIT * 0.9:
            print(f"WARNING {p} is {size} bytes: a script may hold {TEXT_LIMIT} bytes of text, so the panel will soon fail to read it")
    for p, make in FILES.items():
        (ROOT / p).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / p).write_text(make())
        print(p, "written" if p in stale else "unchanged")
    if a.api:
        sim = Sim(a.api)
        for path, make in LAYERS.items():
            reply, saved = sim.save_layer(path, make())
            print(path, json.dumps(reply)[:160], json.dumps(saved)[:100])
