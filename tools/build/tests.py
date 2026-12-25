"""Test scenes that belong to no single builder.

    sim/scenes/tests/hardware_sizes.usda          the gallery, with the check of every model's size
    sim/scenes/tests/hardware_sizes_broken.usda   the same with two faults put in on purpose
    sim/scenes/tests/settle_gallery.usda          the gallery, with the test that every body comes to rest
    sim/scenes/tests/drive.usda                   every wheeled vehicle on a flat floor, with the drive test
    sim/scenes/tests/drive_no_power.usda          the same with one vehicle's motors without power
"""
from build.usd import Mesh, layer, looks, prim, surface, vec, xform
from build import physics, rovers
from build.hardware_surface import camel, camera, component, gallery, model, records

# The two faults of the negative scene: one model is taken away, and one place
# in the gallery shows another machine than its name says.
MISSING, SWAPPED, SHOWN_INSTEAD = "viper", "nova-c", "starship-hls"

def observer(script):
    return prim("Scope", "Verification", prim("Scope", "Observer", 'uniform token info:implementationSource = "sourceAsset"\n'
        f"uniform asset info:sourceAsset = @../../scripts/tests/{script}.rhai@\n", ["LunCoProgramAPI"]))

def sizes(broken=False):
    body = observer("hardware_sizes")
    if not broken:
        return layer("World", prim("Xform", "World", body, refs="@../hardware.usda@"),
                     "Test: every piece of hardware in data/hardware/ stands in the gallery at the size the data gives.")
    # The faults are built into a gallery of the scene's own. Switching a model off in a scene that
    # refers to the gallery does not load: LunCoSim still follows the switched-off model's physics material.
    body += prim("Scope", "ExpectedFault", f'custom string moonbase:faults = "missing:{MISSING},size:{SWAPPED}"\n')
    return gallery(without=(MISSING,), shown={SWAPPED: SHOWN_INSTEAD}, extra=body, up="../../",
                   doc="Negative test: one model is missing and one place shows another machine; the size check must name exactly these two.")

def settle():
    """The gallery with the settle test: every model of the twin, on a flat floor, must come to rest."""
    body = prim("Scope", "Verification", physics.settle_setup(["/World/Gallery", "/World/Scale"]) + prim("Scope", "Observer",
        'uniform token info:implementationSource = "sourceAsset"\nuniform asset info:sourceAsset = @../../scripts/tests/settle.rhai@\n', ["LunCoProgramAPI"]))
    return layer("World", prim("Xform", "World", body, refs="@../hardware.usda@"),
                 "Test: every model of the twin, set down on the gallery's floor, comes to rest where it stands.")

# ---------------------------------------------------------------- driving
DRIVE_GAP_M = 6.0                   # room between two vehicles of the drive test, side by side
FIELD_M = 400.0                     # the floor of the drive test: each vehicle has more than 150 m ahead of it

def vehicles():
    """(record, where its vehicle is written) for every record that drives: its component if LunCoSim's
    brake holds it, and else the vehicle written beside the components (see rovers.py)."""
    global _VEHICLES
    if _VEHICLES is None:
        _VEHICLES = [(r, f"sim/components/{r['id']}.usda" if rovers.plan(r, model(r))["hold"]["holds"] else f"{rovers.DRIVABLE}/{r['id']}.usda")
                     for r in records() if rovers.drivable(r)]
    return _VEHICLES
_VEHICLES = None

def drive(fault=None):
    """Every vehicle of the twin side by side on a flat floor, each looking along -Z, with the drive test.
    `fault` (a hardware id) takes that vehicle's drive away on purpose: the source that feeds its motors
    gives no voltage, so it must be found not to move."""
    rules = physics.settings()["drive_test"]; g, x, names = "", 0.0, []
    for r, where in vehicles():
        w = r["width_m"]; x += w / 2
        body = xform((x, physics.drop(), 0.0))
        if r["id"] == fault: body += 'over "PowerSource"\n{\n    double inputs:voltage = 0.0\n}\n'
        g += prim("Xform", camel(r["id"]), body, refs=f"@../../{where[len('sim/'):]}@</{camel(r['id'])}>"); names.append(camel(r["id"]))
        x += w / 2 + DRIVE_GAP_M
    ground = Mesh(); ground.box((x / 2, -0.25, 0.0), (FIELD_M, 0.5, FIELD_M))
    setup = 'custom string moonbase:vehicles = "%s"\n' % ",".join(f"/World/Vehicles/{n}" for n in names)
    for key, value in rules.items():
        if key != "what": setup += f"custom double moonbase:{key} = {float(value)!r}\n"
    body = looks("/World", surface("Ground", (0.13, 0.13, 0.135), 0.0, 0.95))
    body += prim("DistantLight", "Sun", 'double3 xformOp:rotateXYZ = (-32, 38, 0)\nuniform token[] xformOpOrder = ["xformOp:rotateXYZ"]\nfloat inputs:shadow:distance = 400\n', refs="@lunco://lighting/sun.usda@</Sun>")
    body += prim("DomeLight", "Fill", "float inputs:intensity = 12000\n")
    body += ground.usd("Ground", "/World/Looks/Ground", collide=True) + physics.gravity() + prim("Xform", "Vehicles", g)
    body += camera("All", (0.8 * x, 0.35 * x, 1.0 * x), (x / 2, 1.0, 0.0))
    # somebody to take control with: LunCoSim lets a person drive a vehicle only from an avatar
    body += prim("Camera", "Avatar", f"uniform bool lunco:avatar = true\ndouble3 lunco:cameraLookAt = {vec((x / 2, 1.0, 0.0))}\nfloat focalLength = 24\n" + xform((x / 2, 6.0, 0.45 * x)),
                 ["LunCoCameraAPI", "LunCoAvatarAPI"], refs="@lunco://components/cameras/lunar_surface_camera.usda@</LunarSurfaceCamera>")
    body += prim("Scope", "Verification", prim("Scope", "Drive", setup) + prim("Scope", "Observer",
        'uniform token info:implementationSource = "sourceAsset"\nuniform asset info:sourceAsset = @../../scripts/tests/drive.rhai@\n', ["LunCoProgramAPI"]))
    if fault: body += prim("Scope", "ExpectedFault", f'custom string moonbase:faults = "stuck:{camel(fault)}"\n')
    return layer("World", prim("Xform", "World", body),
                 f"Negative test: the motors of {fault} get no power; the drive test must name it." if fault else
                 "Test: every wheeled vehicle of the twin drives forward, back and turns on a flat floor, and stays upright.")

def drive_on_terrain():
    """The scene made for driving (sim/scenes/drive.usda, tools/build/base.py) with the drive test: every
    vehicle drives forward, back and turns on the ground of the ridge."""
    rules = physics.settings()["drive_test"]
    setup = 'custom string moonbase:vehicles = "%s"\n' % ",".join(f"/World/Vehicles/{camel(r['id'])}" for r, _ in vehicles())
    setup += f"custom double moonbase:set_down_m = {physics.drop()!r}\n"        # no floor here: each vehicle is measured against where the scene set it down
    for key, value in rules.items():
        if key != "what": setup += f"custom double moonbase:{key} = {float(value)!r}\n"
    body = prim("Scope", "Verification", prim("Scope", "Drive", setup) + prim("Scope", "Observer",
        'uniform token info:implementationSource = "sourceAsset"\nuniform asset info:sourceAsset = @../../scripts/tests/drive.rhai@\n', ["LunCoProgramAPI"]))
    return layer("World", prim("Xform", "World", body, refs="@../drive.usda@"),
                 "Test: every wheeled vehicle of the twin drives forward, back and turns on the terrain of the Connecting Ridge, and stays upright.")

def panel_drive():
    """The scene made for driving with the test that presses the panel's vehicle buttons."""
    body = prim("Scope", "Verification", prim("Scope", "Observer",
        'uniform token info:implementationSource = "sourceAsset"\nuniform asset info:sourceAsset = @../../scripts/tests/panel_drive.rhai@\n', ["LunCoProgramAPI"]))
    return layer("World", prim("Xform", "World", body, refs="@../drive.usda@"),
                 "Test: the panel's vehicle buttons put the user at the wheel of a vehicle, and the Fly freely button gives it back with its brake on.")

DRIVE_FAULT = "viper"

LAYERS = {
    "sim/scenes/tests/drive_terrain.usda": drive_on_terrain,
    "sim/scenes/tests/panel_drive.usda": panel_drive,
    "sim/scenes/tests/drive.usda": drive,
    "sim/scenes/tests/drive_no_power.usda": lambda: drive(DRIVE_FAULT),
    "sim/scenes/tests/settle_gallery.usda": settle,
    "sim/scenes/tests/hardware_sizes.usda": sizes,
    "sim/scenes/tests/hardware_sizes_broken.usda": lambda: sizes(True),
}
# the vehicle of every record that drives but that the brake does not hold
LAYERS.update({where: (lambda r=r: component(r, drive=True)) for r, where in vehicles() if where.startswith(rovers.DRIVABLE)})
