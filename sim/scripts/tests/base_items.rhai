// @timing presentation
// A scene of the base holds what data/base.json lists for its phase, and each
// item stands on the ground.
//
// The script reads data/base.json and data/sites.json itself, so it compares
// the scene with the data and not with what the builder thought. The scene
// says which phase it shows (/World/Base, moonbase:phase). From the data the
// script works out what must stand there: everything the phases up to this one
// add, less what they remove. Then it looks at every prim under
// /World/Base/<zone>/ and names each fault:
//   missing:Name      the data lists the item, the scene has no prim for it
//   not-kept:Name     the same, for an item the phase before already had
//   unexpected:Name   a prim that the data does not list for this phase
//   hardware:Name     the prim says it is another piece of hardware
//   moved:Name        the item is not where the data puts it (east and north of the pin)
//   floating:Name     the item is above the ground by more than the tolerance
//   buried:Name       the item is below the ground by more than the tolerance
//   count:hardware    the scene has another number of that hardware than the data
//
// A scene of the twin must have no faults. A test scene with a fault put in on
// purpose carries the prim /World/ExpectedFault, which names the fault that
// must be found (and the other faults that follow from it); the check then
// passes only when exactly those are found.
const BASE = "/World/Base";
const TIMEOUT_TICKS = 6000;
const PLACE_TOLERANCE_M = 1.0;
const TITLE = "BASE ITEMS";
const CHANNEL = "BASE_ITEMS";

fn simulation_dependencies(me, ctx) {
    #{ modelica_entities: [], entity_reads: [], entity_writes: [], query_reads: ["TerrainHeight", "QueryUsdPrim"], required_inputs: [] }
}

fn on_start(me, ctx) {
    this.done = false;
    this.waited = 0;
    this.base_task = twin_read("data/base.json");
    this.sites_task = twin_read("data/sites.json");
    this.base = ();
    this.sites = ();
    this.waiting_for = "data/base.json";
}

fn finish(checks) {
    this.done = true;
    report_verdict(checks, TITLE, CHANNEL);
}

fn ground(x, z) {
    let q = query("TerrainHeight", #{ x: x, z: z });
    if q == () || q.found != true { return (); }
    q.height
}

// One attribute of a prim, or () when the prim or the attribute is not there.
fn prim_attr(path, name) {
    let q = query("QueryUsdPrim", #{ path: path, attrs: [name] });
    if type_of(q) != "map" || type_of(q.attrs) != "map" { return (); }
    q.attrs[name]
}

// The paths of a prim's children, or () when the prim is not there.
fn prim_children(path) {
    let q = query("QueryUsdPrim", #{ path: path, attrs: [], children: true });
    if type_of(q) != "map" || type_of(q.children) != "array" { return (); }
    q.children
}

fn leaf(path) {
    let parts = path.split("/");
    parts[parts.len() - 1]
}

// What stands in the scene of a phase, by name: every earlier phase's items, less what was removed.
fn present(base, phase) {
    let out = #{};
    for p in base.phases {
        if p.id > phase { break; }
        for r in p.removes { out.remove(r.name); }
        for i in p.adds { out[i.name] = i; }
    }
    out
}

fn on_tick(me, ctx) {
    if this.done { return; }
    this.waited += 1;
    if this.waited > TIMEOUT_TICKS { this.finish([t_true(false, "timed out waiting for " + this.waiting_for)]); return; }
    if this.base == () {
        let got = twin_read_result(this.base_task);
        if got == () { return; }
        if got.ok != true { this.finish([t_true(false, "data/base.json: " + got.error)]); return; }
        this.base = parse_json(got.text);
    }
    this.waiting_for = "data/sites.json";
    if this.sites == () {
        let got = twin_read_result(this.sites_task);
        if got == () { return; }
        if got.ok != true { this.finish([t_true(false, "data/sites.json: " + got.error)]); return; }
        this.sites = parse_json(got.text).sites;
    }
    this.waiting_for = "the terrain";
    if ground(0.0, 0.0) == () { return; }                       // the terrain is still being prepared
    this.waiting_for = "the prim " + BASE;
    let zones = prim_children(BASE);
    if zones == () { return; }                                   // the scene is still loading
    let base = this.base;
    let phase = prim_attr(BASE, "moonbase:phase");
    if type_of(phase) == "()" { this.finish([t_true(false, BASE + " does not say which phase it shows")]); return; }

    // The pin: every place in data/base.json is metres east and north of it.
    let pin = ();
    for s in this.sites { if s.id == base.site { pin = site_position(#{ lat: s.lat, lon: s.lon, height: 0.0 }); } }
    if pin == () { this.finish([t_true(false, "site " + base.site + " is not in data/sites.json")]); return; }

    let expected = present(base, phase);
    let before = if phase > 1 { present(base, phase - 1) } else { #{} };
    let tolerance = base.tests.on_ground_tolerance_m;
    let faults = [];
    let seen = #{};
    let counts = #{};
    let measured = 0;
    let worst = 0.0;
    for zone in zones {
        let inside = prim_children(zone);
        if inside == () { continue; }
        for path in inside {
            let name = leaf(path);
            let hardware = prim_attr(path, "moonbase:hardware");
            if type_of(hardware) == "()" { continue; }           // not an item: a material scope, say
            seen[name] = true;
            counts[hardware] = if hardware in counts { counts[hardware] + 1 } else { 1 };
            if !(name in expected) { faults.push("unexpected:" + name); continue; }
            let item = expected[name];
            if item.hardware != hardware { faults.push("hardware:" + name); }
            if leaf(zone) != item.zone { faults.push("moved:" + name); continue; }
            let id = find_path(path);
            if type_of(id) != "i64" || id <= 0 { faults.push("missing:" + name); continue; }
            let at = world_pos(id);
            let x = pin[0] + item.east_m; let zz = pin[2] - item.north_m;
            let apart = ((at[0] - x) * (at[0] - x) + (at[2] - zz) * (at[2] - zz)).sqrt();
            if apart > PLACE_TOLERANCE_M { faults.push("moved:" + name); continue; }
            let g = ground(at[0], at[2]);
            if g == () { faults.push("floating:" + name); continue; }
            measured += 1;
            let off = at[1] - g;
            if off.abs() > worst { worst = off.abs(); }
            if off > tolerance { faults.push("floating:" + name); }
            if off < -tolerance { faults.push("buried:" + name); }
        }
    }
    let wanted = #{};
    for name in expected.keys() {
        let hw = expected[name].hardware;
        wanted[hw] = if hw in wanted { wanted[hw] + 1 } else { 1 };
        if !(name in seen) { faults.push(if name in before { "not-kept:" + name } else { "missing:" + name }); }
    }
    for hw in wanted.keys() { if !(hw in counts) || counts[hw] != wanted[hw] { faults.push("count:" + hw); } }
    for hw in counts.keys() { if !(hw in wanted) { faults.push("count:" + hw); } }
    faults.sort();

    // A scene with a fault put in on purpose says which faults must be found.
    let expected_faults = [];
    let named = prim_attr("/World/ExpectedFault", "moonbase:faults");
    let on_purpose = type_of(named) == "string";
    if on_purpose {
        for f in named.split(",") { expected_faults.push(f); }
        expected_faults.sort();
    }
    print("[base-items] phase " + phase + ": the data lists " + expected.len() + " items, the scene has " + seen.len()
        + "; " + measured + " measured against the ground, largest gap " + worst + " m (tolerance " + tolerance + " m); faults " + faults + ", expected " + expected_faults);

    let checks = [
        t_true(expected.len() > 0, "data/base.json lists nothing for phase " + phase),
        t_true(on_purpose || measured == expected.len(), "only " + measured + " of " + expected.len() + " items could be measured against the ground"),
        t_true(faults.len() == expected_faults.len(), "faults " + faults + ", expected " + expected_faults)
    ];
    for f in expected_faults { checks.push(t_true(faults.contains(f), "the check did not notice " + f)); }
    for f in faults { checks.push(t_true(expected_faults.contains(f), "fault " + f)); }
    // Phase N keeps what phase N-1 had unless the data removes it.
    let removed = [];
    for p in base.phases { if p.id == phase { for r in p.removes { removed.push(r.name); } } }
    let kept = 0;
    for name in before.keys() {
        if removed.contains(name) { checks.push(t_true(!(name in seen), name + " is removed by the data in phase " + phase + " but still stands in the scene")); }
        else { kept += 1; checks.push(t_true(on_purpose || name in seen, name + " of phase " + (phase - 1) + " is not in the scene of phase " + phase)); }
    }
    print("[base-items] phase " + phase + ": " + kept + " items kept from the phase before, " + removed.len() + " removed by the data");
    this.finish(checks);
}
