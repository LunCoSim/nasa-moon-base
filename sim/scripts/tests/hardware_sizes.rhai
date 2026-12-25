// @timing presentation
// Every piece of hardware in data/hardware/*.json stands in the gallery at the
// size the data gives.
//
// The script reads the data files itself and measures each model in the scene:
// the box round all its meshes (their `extent`, which USD keeps in the model's
// own frame; the models have no transforms inside, but for the wheels of a
// vehicle, each a prim at the wheel's place: those are measured where they
// stand under their load, see tools/build/rovers.py). Faults:
//   missing   the gallery has no model for a record of the data
//   size      height, width or length differs from the data by more than 5 %,
//             the tolerance of data/README.md
//   offset    the model does not stand on the ground at its own origin
//
// A normal scene must have no faults. The negative scene carries the prim
// /World/ExpectedFault naming the faults put in on purpose; there the check
// must name exactly those.
const GALLERY = "/World/Gallery";
const FILES = ["data/hardware/landers.json", "data/hardware/surface.json"];
const TOLERANCE = 0.05;
const GROUND_M = 0.05;
const TIMEOUT_TICKS = 3000;
const TITLE = "HARDWARE SIZES";
const CHANNEL = "HARDWARE_SIZES";

fn simulation_dependencies(me, ctx) {
    #{ modelica_entities: [], entity_reads: [], entity_writes: [], query_reads: ["QueryUsdPrim"], required_inputs: [] }
}

fn on_start(me, ctx) {
    this.done = false;
    this.waited = 0;
    this.tasks = [];
    for f in FILES { this.tasks.push(twin_read(f)); }
    this.records = ();
    this.partial = [];              // the records of the files read so far
    this.read = 0;                  // how many files have been read
}

fn finish(checks) {
    this.done = true;
    report_verdict(checks, TITLE, CHANNEL);
}

fn camel(id) {
    let out = "";
    for w in id.split("-") { if w.len() > 0 { out += w.sub_string(0, 1).to_upper() + w.sub_string(1); } }
    out
}

fn off(measured, wanted) { (measured - wanted).abs() / wanted }

fn on_tick(me, ctx) {
    if this.done { return; }
    this.waited += 1;
    if this.waited > TIMEOUT_TICKS { this.finish([t_true(false, "timed out waiting for the data files or the scene")]); return; }
    if this.records == () {
        // A read gives its result once. Each file's records are kept as they
        // arrive, so a file that is ready a tick earlier is not asked for twice.
        while this.read < this.tasks.len() {
            let got = twin_read_result(this.tasks[this.read]);
            if got == () { return; }
            if got.ok != true { this.finish([t_true(false, "hardware data: " + got.error)]); return; }
            for r in parse_json(got.text).hardware { this.partial.push(r); }
            this.read += 1;
        }
        this.records = this.partial;
    }
    let root = query("QueryUsdPrim", #{ path: GALLERY, attrs: [], children: true });
    if type_of(root) == "()" { return; }                         // the scene is still loading
    let present = #{};
    for path in root.children { present[path] = true; }

    let faults = [];
    let measured = 0;
    let worst = 0.0;
    for r in this.records {
        let path = GALLERY + "/" + camel(r.id);
        // What is drawn is under Geometry; the model's collision shapes are beside it and are not its size.
        let q = if path in present { query("QueryUsdPrim", #{ path: path + "/Geometry", attrs: [], children: true }) } else { () };
        if type_of(q) == "()" || type_of(q.children) != "array" { faults.push("missing:" + r.id); continue; }
        let lo = (); let hi = ();
        for child in q.children {
            let m = query("QueryUsdPrim", #{ path: child, attrs: ["extent"] });
            if type_of(m) == "()" { continue; }
            let e = m.attrs["extent"];
            if type_of(e) == "()" { continue; }                  // a scope of materials, say
            if lo == () { lo = [e[0][0], e[0][1], e[0][2]]; hi = [e[1][0], e[1][1], e[1][2]]; }
            for i in 0..3 {
                if e[0][i] < lo[i] { lo[i] = e[0][i]; }
                if e[1][i] > hi[i] { hi[i] = e[1][i]; }
            }
        }
        if lo == () { faults.push("missing:" + r.id); continue; }
        // A vehicle's wheels are beside Geometry: each at its place, lower than it stands by what its spring gives way.
        let whole = query("QueryUsdPrim", #{ path: path, attrs: [], children: true });
        for wheel in whole.children {
            if !wheel.contains("/Wheel_") { continue; }
            let w = query("QueryUsdPrim", #{ path: wheel, attrs: ["xformOp:translate", "moonbase:load_n", "physxVehicleSuspension:springStrength"] });
            let drawn = query("QueryUsdPrim", #{ path: wheel + "/Render", attrs: [], children: true });
            if type_of(w) == "()" || type_of(drawn) == "()" || type_of(drawn.children) != "array" { continue; }
            let at = w.attrs["xformOp:translate"];
            let stands = [at[0], at[1] + w.attrs["moonbase:load_n"] / w.attrs["physxVehicleSuspension:springStrength"], at[2]];
            for child in drawn.children {
                let m = query("QueryUsdPrim", #{ path: child, attrs: ["extent"] });
                if type_of(m) == "()" || type_of(m.attrs["extent"]) == "()" { continue; }
                let e = m.attrs["extent"];
                for i in 0..3 {
                    if e[0][i] + stands[i] < lo[i] { lo[i] = e[0][i] + stands[i]; }
                    if e[1][i] + stands[i] > hi[i] { hi[i] = e[1][i] + stands[i]; }
                }
            }
        }
        measured += 1;
        let gaps = [off(hi[1] - lo[1], r.height_m), off(hi[0] - lo[0], r.width_m), off(hi[2] - lo[2], r.length_m)];
        let bad = false;
        for g in gaps { if g > worst { worst = g; } if g > TOLERANCE { bad = true; } }
        if bad { faults.push("size:" + r.id); continue; }
        let centre_off = ((hi[0] + lo[0]) / 2.0).abs().max(((hi[2] + lo[2]) / 2.0).abs());
        if lo[1].abs() > GROUND_M.max(TOLERANCE * r.height_m) || centre_off > 0.25 * r.width_m.max(r.length_m) { faults.push("offset:" + r.id); }
    }
    faults.sort();

    let expected = [];
    let mark = query("QueryUsdPrim", #{ path: "/World/ExpectedFault", attrs: ["moonbase:faults"] });
    let on_purpose = type_of(mark) == "map" && type_of(mark.attrs) == "map" && type_of(mark.attrs["moonbase:faults"]) == "string";
    if on_purpose {
        for f in mark.attrs["moonbase:faults"].split(",") { expected.push(f); }
        expected.sort();
    }
    print("[hardware-sizes] " + this.records.len() + " records, " + measured + " models measured, largest difference "
        + (worst * 100.0) + " %; faults " + faults + ", expected " + expected);
    let checks = [
        t_true(this.records.len() > 0, "data/hardware/ lists nothing"),
        t_true(on_purpose || measured == this.records.len(), "only " + measured + " of " + this.records.len() + " models could be measured"),
        t_true(faults.len() == expected.len(), "faults " + faults + ", expected " + expected)
    ];
    for f in expected { checks.push(t_true(faults.contains(f), "the size check did not notice " + f)); }
    for f in faults { checks.push(t_true(expected.contains(f), "fault " + f)); }
    this.finish(checks);
}
