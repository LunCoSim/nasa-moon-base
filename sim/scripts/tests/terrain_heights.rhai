// @timing presentation
// The terrain of this scene has the heights NASA's LOLA instrument measured.
//
// data/terrain.json lists places with the height read straight from the raw
// LOLA file (by `python3 -m build.sites heights`, which does not use LunCoSim).
// Here the same places are asked of the running terrain. A place passes when
// the two heights differ by less than the tolerance in data/terrain.json.
//
// Negative cases, so that a pass means something: the same comparison must
// fail for most places when the map is read 6 km to the east of where it
// should be, and when east and west are swapped.
const TIMEOUT_TICKS = 6000;
const TITLE = "TERRAIN HEIGHTS";
const CHANNEL = "TERRAIN_HEIGHTS";

fn simulation_dependencies(me, ctx) {
    #{ modelica_entities: [], entity_reads: [], entity_writes: [], query_reads: ["TerrainHeight"], required_inputs: [] }
}

fn on_start(me, ctx) {
    this.done = false;
    this.waited = 0;
    this.pending = twin_read("data/terrain.json");
    this.data = ();
}

fn finish(checks) {
    this.done = true;
    report_verdict(checks, TITLE, CHANNEL);
}

// The height above the Moon's reference sphere that the terrain has at a place, or () off the map.
// LunCoSim bends the flat map onto a sphere of radius `r`; take that bend out again.
fn measured(x, z, r) {
    let q = query("TerrainHeight", #{ x: x, z: z });
    if q == () || q.found != true { return (); }
    q.height - ((r * r - x * x - z * z).sqrt() - r)
}

fn on_tick(me, ctx) {
    if this.done { return; }
    this.waited += 1;
    if this.waited > TIMEOUT_TICKS { this.finish([t_true(false, "timed out waiting for the terrain or data/terrain.json")]); return; }
    if this.data == () {
        let got = twin_read_result(this.pending);
        if got == () { return; }
        if got.ok != true { this.finish([t_true(false, "data/terrain.json: " + got.error)]); return; }
        this.data = parse_json(got.text);
    }
    let ready = query("TerrainHeight", #{ x: 0.0, z: 0.0 });
    if ready == () || ready.found != true { return; }

    // Which prepared terrain is this scene standing on? The one centred where the scene is anchored.
    let frame = site_frame();
    let key = "";
    for name in this.data.terrains.keys() {
        let t = this.data.terrains[name];
        if (t.lat - frame.lat).abs() < 1.0e-6 && (wrap_lon(t.lon - frame.lon)).abs() < 1.0e-6 { key = name; }
    }
    if key == "" { this.finish([t_true(false, "no terrain of data/terrain.json is centred at " + frame.lat + ", " + frame.lon)]); return; }
    let r = frame.radius_m + this.data.terrains[key].datum_m;
    let tolerance = this.data.tests.tolerance_m[key];
    let shift = this.data.tests.shift_m;

    let checks = [];
    let n = 0; let worst = 0.0; let shifted_wrong = 0; let mirrored_wrong = 0;
    for h in this.data.heights {
        if !(key in h.lola_m) { continue; }
        let expected = h.lola_m[key];
        let p = site_position(#{ lat: h.lat, lon: h.lon, height: 0.0 });
        let got = measured(p[0], p[2], r);
        n += 1;
        if got == () { checks.push(t_true(false, h.site + ": the terrain has no ground there")); continue; }
        let error = (got - expected).abs();
        if error > worst { worst = error; }
        checks.push(t_true(error <= tolerance, h.site + ": terrain " + got + " m, LOLA " + expected + " m, apart by more than " + tolerance + " m"));
        let east = measured(p[0] + shift, p[2], r);
        if east == () || (east - expected).abs() > tolerance { shifted_wrong += 1; }
        let mirror = measured(-p[0], p[2], r);
        if mirror == () || (mirror - expected).abs() > tolerance { mirrored_wrong += 1; }
    }
    print("[terrain-heights] " + key + ": " + n + " places, largest difference " + worst + " m (tolerance " + tolerance + " m); wrong when shifted " + shifted_wrong + ", wrong when mirrored " + mirrored_wrong);
    checks.push(t_true(n >= 3, "only " + n + " places to compare on " + key));
    checks.push(t_true(shifted_wrong * 2 > n, "negative case: a map read " + shift + " m to the east still matches at " + (n - shifted_wrong) + " of " + n + " places"));
    checks.push(t_true(mirrored_wrong * 2 > n, "negative case: a map with east and west swapped still matches at " + (n - mirrored_wrong) + " of " + n + " places"));
    this.finish(checks);
}
