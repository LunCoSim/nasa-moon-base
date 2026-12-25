"""Test scenes that belong to no single builder.

    sim/scenes/tests/hardware_sizes.usda          the gallery, with the check of every model's size
    sim/scenes/tests/hardware_sizes_broken.usda   the same with two faults put in on purpose
"""
from build.usd import layer, prim
from build.hardware_surface import camel

# The two faults of the negative scene: one model is taken away, and one place
# in the gallery shows another machine than its name says.
MISSING, SWAPPED, SHOWN_INSTEAD = "viper", "nova-c", "starship-hls"

def observer(script):
    return prim("Scope", "Verification", prim("Scope", "Observer", 'uniform token info:implementationSource = "sourceAsset"\n'
        f"uniform asset info:sourceAsset = @../../scripts/tests/{script}.rhai@\n", ["LunCoProgramAPI"]))

def sizes(broken=False):
    body = observer("hardware_sizes")
    if broken:
        body += prim("Scope", "ExpectedFault", f'custom string moonbase:faults = "missing:{MISSING},size:{SWAPPED}"\n')
        body += prim("", "Gallery",
                     prim("", camel(MISSING), "", over=True).replace(f'over "{camel(MISSING)}"', f'over "{camel(MISSING)}" (\n    active = false\n)', 1)
                     + prim("", camel(SWAPPED), "", refs=f"@../../components/{SHOWN_INSTEAD}.usda@</{camel(SHOWN_INSTEAD)}>", over=True), over=True)
    doc = ("Negative test: one model is missing and one place shows another machine; the size check must name exactly these two."
           if broken else "Test: every piece of hardware in data/hardware/ stands in the gallery at the size the data gives.")
    return layer("World", prim("Xform", "World", body, refs="@../hardware.usda@"), doc)

LAYERS = {
    "sim/scenes/tests/hardware_sizes.usda": sizes,
    "sim/scenes/tests/hardware_sizes_broken.usda": lambda: sizes(True),
}
