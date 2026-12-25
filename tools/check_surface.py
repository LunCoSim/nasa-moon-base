#!/usr/bin/env python3
"""Check that each surface model in the twin has the size its data record gives.

    tools/check_surface.py                     every record of data/hardware/surface.json
    tools/check_surface.py --data FILE         the same against another data file (used to show that the check fails)

For every record the saved component (the record's `component`, a file under
sim/components/) is measured from its points: height (Y), width (X) and length
(Z). Each must be within 5 % of the record's height_m, width_m and length_m.
The model must also stand on the ground (lowest point at 0) with the centre of
its footprint at the origin, stay under the face budget, and be what
tools/build/hardware_surface.py makes from that record now: a file that is not
means the data or the builder changed and tools/build.sh was not run. Exits 1
and names the model when one is off. Needs only Python; LunCoSim is not used.
"""
import argparse, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import hardware_surface as hs

TOLERANCE, FACES = 0.05, 15000

POINTS, COUNTS, TRIPLE = re.compile(r"point3f\[\] points = \[(.*)\]"), re.compile(r"int\[\] faceVertexCounts = \[(.*)\]"), re.compile(r"\(([^()]*)\)")
FIELDS = ("height_m", "width_m", "length_m")

def measure(path):
    """Size, bounds and face count of a saved component, from the points of its meshes."""
    text = Path(path).read_text()
    if "xformOp" in text: raise ValueError("the component moves its parts with transforms; this check reads points only")
    text = text[text.index('def Xform "Geometry"'):]             # what is drawn; the collision shapes are tools/check_physics.py's
    pts = [tuple(float(v) for v in t.split(",")) for line in POINTS.findall(text) for t in TRIPLE.findall(line)]
    lo, hi = [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]
    faces = sum(len(line.split(",")) for line in COUNTS.findall(text))
    return {"height_m": hi[1] - lo[1], "width_m": hi[0] - lo[0], "length_m": hi[2] - lo[2]}, lo, hi, faces

def check(record):
    """The faults of one record's saved component as text (empty when it fits), its size and its face count."""
    none = dict.fromkeys(FIELDS, float("nan"))
    if record["id"] not in hs.MODELS: return [f"no model for {record['id']}"], none, 0
    path = hs.ROOT / record["component"]
    if not path.exists(): return [f"{record['component']} is not there: run tools/build.sh"], none, 0
    size, lo, hi, faces = measure(path); out = []
    for field in FIELDS:
        want, got = record[field], size[field]
        if abs(got - want) > TOLERANCE*want:
            out.append(f"{field} is {got:.3f} m in {record['component']} but {want} m in the data ({(got/want - 1)*100:+.1f} %)")
    if abs(lo[1]) > 1e-3: out.append(f"lowest point is at {lo[1]:.4f} m, not on the ground")
    if abs(lo[0] + hi[0]) > 2e-3 or abs(lo[2] + hi[2]) > 2e-3: out.append("footprint is not centred on the origin")
    if faces > FACES: out.append(f"{faces} faces, more than {FACES}")
    m = hs.model(record); made = m.size()
    if m.faces() != faces or any(abs(made[k] - size[k]) > 2e-3 for k in FIELDS):
        out.append("the saved component is not what the builder makes from this record (" + " x ".join(f"{made[k]:.2f}" for k in FIELDS)
                   + f" m, {m.faces()} faces): run tools/build.sh")
    return out, size, faces

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=str(hs.DATA / "surface.json"))
    a = ap.parse_args()
    records = json.loads(Path(a.data).read_text())["hardware"]; bad = 0
    print(f"{'id':24}{'height':>8}{'width':>8}{'length':>8}{'faces':>7}  phase  assumed")
    for r in records:
        faults, size, faces = check(r)
        sizes = "".join(f"{size[k]:8.2f}" for k in ("height_m", "width_m", "length_m"))
        print(f"{r['id']:24}{sizes}{faces:7d}  {r.get('phase', '-')!s:5}  {', '.join(r['assumed']) or '-'}")
        for f in faults: print(f"  FAIL {r['id']}: {f}"); bad += 1
    missing = sorted(set(hs.MODELS) - {r["id"] for r in records})
    for i in missing: print(f"  FAIL {i}: a model without a data record"); bad += 1
    print(f"{len(records)} models checked, {bad} faults" if bad else f"{len(records)} models checked: all within {TOLERANCE:.0%} of the data")
    sys.exit(1 if bad else 0)
