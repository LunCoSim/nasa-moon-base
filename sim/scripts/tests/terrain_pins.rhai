// @timing presentation
// Every site of data/sites.json has a pin where the data says it is.
//
// The script reads data/sites.json itself, so it compares the scene with the
// data and not with what the builder thought. For each site it asks LunCoSim
// where that latitude and longitude is in the scene, and looks at the prim
// /World/Pins/<site id with underscores>:
//   missing      the scene holds the place but has no pin for it
//   moved        the pin is farther from the place than the tolerance
//   off-ground   the pin is at the right place on the map but not on the terrain's surface
//   unexpected   a pin for a place the scene's terrain does not hold
//
// A normal scene must have no faults. The negative scene has two faults put in
// on purpose (data/terrain.json, tests.broken_pins) and carries the prim
// /World/Verification/ExpectFaults; there the check must name exactly these two.
const ROOT = "/World";
const TIMEOUT_TICKS = 6000;
const TITLE = "SITE PINS";
const CHANNEL = "TERRAIN_PINS";

fn simulation_dependencies(me, ctx) {
    #{ modelica_entities: [], entity_reads: [], entity_writes: [], query_reads: ["TerrainHeight"], required_inputs: [] }
}

fn on_start(me, ctx) {
    this.done = false;
    this.waited = 0;
    this.sites_task = twin_read("data/sites.json");
    this.settings_task = twin_read("data/terrain.json");
    this.sites = ();
    this.settings = ();
}

fn finish(checks) {
    this.done = true;
    report_verdict(checks, TITLE, CHANNEL);
}

fn exists(path) {
    let id = find_path(path);
    type_of(id) == "i64" && id > 0
}

fn ground(x, z) {
    let q = query("TerrainHeight", #{ x: x, z: z });
    if q == () || q.found != true { return (); }
    q.height
}

fn on_tick(me, ctx) {
    if this.done { return; }
    this.waited += 1;
    if this.waited > TIMEOUT_TICKS { this.finish([t_true(false, "timed out waiting for the terrain or the data files")]); return; }
    if this.sites == () {
        let got = twin_read_result(this.sites_task);
        if got == () { return; }
        if got.ok != true { this.finish([t_true(false, "data/sites.json: " + got.error)]); return; }
        this.sites = parse_json(got.text).sites;
    }
    if this.settings == () {
        let got = twin_read_result(this.settings_task);
        if got == () { return; }
        if got.ok != true { this.finish([t_true(false, "data/terrain.json: " + got.error)]); return; }
        this.settings = parse_json(got.text);
    }
    let has_terrain = exists(ROOT + "/Terrain");
    if has_terrain && ground(0.0, 0.0) == () { return; }        // the terrain is still being prepared

    let frame = site_frame();
    let tolerance = this.settings.tests.pin_tolerance_m;
    let margin = if has_terrain { this.settings.pins.south_pole.edge_margin_m } else { 0.0 };
    let faults = [];
    let pins = 0;
    for s in this.sites {
        let name = s.id;
        name.replace("-", "_");
        let path = ROOT + "/Pins/" + name;
        let p = site_position(#{ lat: s.lat, lon: s.lon, height: 0.0 });
        // Does the scene hold this place? A globe holds every place. A terrain holds the places
        // on its map; within `margin` of the map's edge a pin is allowed but not required.
        let held = true; let required = true;
        if has_terrain {
            let near_side = p[1] > -frame.radius_m;
            held = near_side && ground(p[0], p[2]) != ();
            required = held && ground(p[0] + margin, p[2]) != () && ground(p[0] - margin, p[2]) != ()
                && ground(p[0], p[2] + margin) != () && ground(p[0], p[2] - margin) != ();
        }
        if !exists(path) {
            if required { faults.push("missing:" + s.id); }
            continue;
        }
        pins += 1;
        if !held { faults.push("unexpected:" + s.id); continue; }
        let at = world_pos(find_path(path));
        if has_terrain {
            // A terrain is a flat map bent onto the Moon, with heights set straight up from the
            // map. So compare places on the map (east and south), then the height with the ground.
            let apart = ((at[0] - p[0]) * (at[0] - p[0]) + (at[2] - p[2]) * (at[2] - p[2])).sqrt();
            if apart > tolerance { faults.push("moved:" + s.id); continue; }
            let g = ground(at[0], at[2]);
            if g == () || (at[1] - g).abs() > tolerance { faults.push("off-ground:" + s.id); }
        } else {
            // On the globe the pin stands on the reference sphere: compare the two points in space.
            let apart = ((at[0] - p[0]) * (at[0] - p[0]) + (at[1] - p[1]) * (at[1] - p[1]) + (at[2] - p[2]) * (at[2] - p[2])).sqrt();
            if apart > tolerance { faults.push("moved:" + s.id); }
        }
    }
    faults.sort();

    let expected = [];
    if exists(ROOT + "/Verification/ExpectFaults") {
        let b = this.settings.tests.broken_pins;
        expected = ["missing:" + b.missing, "moved:" + b.moved];
        expected.sort();
    }
    print("[site-pins] " + this.sites.len() + " sites, " + pins + " pins, faults " + faults + ", expected " + expected);
    let checks = [
        t_true(pins > 0, "the scene has no pins at all"),
        t_true(faults.len() == expected.len(), "pin faults " + faults + ", expected " + expected)
    ];
    for f in expected { checks.push(t_true(faults.contains(f), "the pin check did not notice " + f)); }
    for f in faults { checks.push(t_true(expected.contains(f), "pin fault " + f)); }
    this.finish(checks);
}
