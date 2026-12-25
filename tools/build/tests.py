"""Test scenes that belong to no single builder.

    sim/scenes/tests/hardware_sizes.usda          the gallery, with the check of every model's size
    sim/scenes/tests/hardware_sizes_broken.usda   the same with two faults put in on purpose
    sim/scenes/tests/settle_gallery.usda          the gallery, with the test that every body comes to rest
"""
from build.usd import layer, prim
from build import physics
from build.hardware_surface import camel, gallery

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

LAYERS = {
    "sim/scenes/tests/settle_gallery.usda": settle,
    "sim/scenes/tests/hardware_sizes.usda": sizes,
    "sim/scenes/tests/hardware_sizes_broken.usda": lambda: sizes(True),
}
