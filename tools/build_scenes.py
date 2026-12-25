#!/usr/bin/env python3
"""Generate the twin's USD layers and save them through LunCoSim's document API.

    tools/build_scenes.py --api 4177          push every layer into a running LunCoSim
    tools/build_scenes.py --api 4177 --only hardware,base
    tools/build_scenes.py --print NAME        show one layer's source
    tools/build_scenes.py --list              list the layers

Start LunCoSim first (luncosim --no-ui --api 4177) or use tools/build.sh, which
does both. Each module under tools/build/ owns a group of layers and offers
LAYERS: a dict from the layer's path in the twin to a function returning its text.

    hardware_landers.py   sim/components/*.usda of the landers
    hardware_surface.py   sim/components/*.usda of rovers and base equipment, and the gallery scene
    sites.py              the Moon and south pole maps with their pins
    base.py               the base at each phase of the plan
    panel.py              the panel's test scenes (it also writes ui/panel_index.json: see tools/build.sh)
"""
import argparse, importlib, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build.usd import Sim

MODULES = ("hardware_landers", "hardware_surface", "sites", "base", "panel", "tests")

def layers():
    out = {}
    for name in MODULES:
        try: module = importlib.import_module(f"build.{name}")
        except ModuleNotFoundError as e:
            if e.name != f"build.{name}": raise
            continue
        out.update(module.LAYERS)
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--api", type=int); ap.add_argument("--print", dest="show"); ap.add_argument("--only", default=""); ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    LAYERS = layers()
    if a.list: print("\n".join(LAYERS)); sys.exit()
    if a.show: print(LAYERS[next(k for k in LAYERS if a.show in k)]()); sys.exit()
    if not a.api: ap.error("--api PORT, --print NAME or --list")
    sim = Sim(a.api)
    for path, make in LAYERS.items():
        if a.only and not any(k in path for k in a.only.split(",")): continue
        reply, saved = sim.save_layer(path, make())
        print(path, json.dumps(reply)[:200], json.dumps(saved)[:120])
