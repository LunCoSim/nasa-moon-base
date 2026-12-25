// @timing simulation
// Every body of the scene comes to rest where it was set down.
//
// A scene sets each model down a few centimetres above its ground and lets
// gravity do the rest. This script waits (`seconds`) and then measures every
// model twice, one second apart, against the place and attitude the scene gave
// it. The limits are data/physics.json's `settle` and `drop_m`; the builder
// writes them into the scene, on /World/Verification/Settle, because a script
// that runs with the simulation's clock may not read the twin's files. Faults:
//   gone:Name      the model is no longer in the simulation
//   fell:Name      it is lower than its ground allows: it fell through
//   moved:Name     it slid or rolled away (more than `moved_m` sideways)
//   tilted:Name    it leans more than `tilt_deg` away from how it was set down
//   moving:Name    it is not at rest (faster than `speed_m_s`)
//   shifted:Name   a fixed obstacle that is not where the scene put it
// and it fails when nothing came down at all, because then physics is not running
// and nothing was tested.
//
// Which models: every prim with the attribute moonbase:physics ("body" or
// "static", written by the components) up to three levels below the prims
// named in /World/Verification/Settle, moonbase:roots.
//
// A scene of the twin must have no faults. A test scene with a fault put in on
// purpose carries /World/ExpectedFault, moonbase:faults, naming what must be found.
const SETUP = "/World/Verification/Settle";
const TIMEOUT_TICKS = 9000;
const FELL_EXTRA_M = 0.25;            // a body may end this much lower than it was set down, plus the drop
const TITLE = "BODIES SETTLE";
const CHANNEL = "BODIES_SETTLE";

fn simulation_dependencies(me, ctx) {
    #{ modelica_entities: [], entity_reads: [], entity_writes: [], query_reads: ["QueryUsdPrim"], required_inputs: [] }
}

fn on_start(me, ctx) {
    this.done = false;
    this.waited = 0;
    this.rules = ();
    this.bodies = ();
    this.since = 0.0;
    this.first = ();
    this.first_at = 0.0;
    this.waiting_for = "the scene";
}

fn finish(checks) {
    this.done = true;
    report_verdict(checks, TITLE, CHANNEL);
}

fn prim_attrs(path, names) {
    let q = query("QueryUsdPrim", #{ path: path, attrs: names });
    if type_of(q) != "map" || type_of(q.attrs) != "map" { return (); }
    q.attrs
}

fn prim_children(path) {
    let q = query("QueryUsdPrim", #{ path: path, attrs: [], children: true });
    if type_of(q) != "map" || type_of(q.children) != "array" { return (); }
    q.children
}

fn leaf(path) {
    let parts = path.split("/");
    parts[parts.len() - 1]
}

// The models at or below a prim: those that say what their physics is.
fn models_under(path, depth) {
    let out = [];
    let a = prim_attrs(path, ["moonbase:physics", "xformOp:translate", "xformOp:rotateXYZ"]);
    if a != () && type_of(a["moonbase:physics"]) == "string" {
        out.push(#{ path: path, kind: a["moonbase:physics"], at: a["xformOp:translate"], turn: a["xformOp:rotateXYZ"] });
        return out;
    }
    if depth == 0 { return out; }
    let kids = prim_children(path);
    if kids == () { return out; }
    for k in kids { for m in models_under(k, depth - 1) { out.push(m); } }
    out
}

// The upward axis of something turned by USD's rotateXYZ angles (degrees).
fn up_of_turn(turn) {
    if type_of(turn) != "array" { return [0.0, 1.0, 0.0]; }
    let k = 3.141592653589793 / 180.0;
    let a = turn[0] * k; let b = turn[1] * k; let c = turn[2] * k;
    [c.cos() * b.sin() * a.sin() - c.sin() * a.cos(), c.sin() * b.sin() * a.sin() + c.cos() * a.cos(), b.cos() * a.sin()]
}

// The upward axis of a rotation given as (x, y, z, w).
fn up_of_rotation(q) {
    [2.0 * (q[0] * q[1] - q[3] * q[2]), 1.0 - 2.0 * (q[0] * q[0] + q[2] * q[2]), 2.0 * (q[1] * q[2] + q[3] * q[0])]
}

fn sample(bodies) {
    let out = [];
    for b in bodies {
        let id = find_path(b.path);
        if type_of(id) != "i64" || id <= 0 { out.push(()); continue; }
        let p = world_pos(id);
        if type_of(p) != "array" { out.push(()); continue; }
        out.push(#{ pos: p, rot: world_rotation(id) });
    }
    out
}

fn on_tick(me, ctx) {
    if this.done { return; }
    this.waited += 1;
    if this.waited > TIMEOUT_TICKS { this.finish([t_true(false, "timed out waiting for " + this.waiting_for)]); return; }
    if this.bodies == () {
        let setup = prim_attrs(SETUP, ["moonbase:roots", "moonbase:seconds", "moonbase:moved_m", "moonbase:tilt_deg", "moonbase:speed_m_s", "moonbase:drop_m"]);
        if setup == () || type_of(setup["moonbase:roots"]) != "string" { return; }
        for key in ["seconds", "moved_m", "tilt_deg", "speed_m_s", "drop_m"] {
            if type_of(setup["moonbase:" + key]) != "f64" { this.finish([t_true(false, SETUP + " does not give moonbase:" + key)]); return; }
        }
        this.rules = #{ seconds: setup["moonbase:seconds"], moved_m: setup["moonbase:moved_m"], tilt_deg: setup["moonbase:tilt_deg"],
                        speed_m_s: setup["moonbase:speed_m_s"], drop_m: setup["moonbase:drop_m"] };
        let found = [];
        for root in setup["moonbase:roots"].split(",") { for m in models_under(root, 3) { found.push(m); } }
        if found.len() == 0 { return; }
        for m in found {                                       // every model must be in the simulation before the clock starts
            if type_of(m.at) != "array" { this.finish([t_true(false, m.path + " has no place (xformOp:translate)")]); return; }
            let id = find_path(m.path);
            if type_of(id) != "i64" || id <= 0 { return; }
        }
        this.bodies = found;
        this.since = elapsed_seconds();
        this.waiting_for = "the bodies to settle";
        return;
    }
    let rules = this.rules;
    let t = elapsed_seconds() - this.since;
    if t < rules.seconds { return; }
    if this.first == () { this.first = sample(this.bodies); this.first_at = elapsed_seconds(); return; }
    let dt = elapsed_seconds() - this.first_at;
    if dt < 1.0 { return; }
    let now = sample(this.bodies);

    let faults = [];
    let came_down = 0; let n_bodies = 0;
    let worst_moved = 0.0; let worst_tilt = 0.0; let worst_speed = 0.0; let worst_fell = 0.0;
    for i in 0..this.bodies.len() {
        let b = this.bodies[i]; let name = leaf(b.path);
        if now[i] == () || this.first[i] == () { faults.push("gone:" + name); continue; }
        let p = now[i].pos; let q = this.first[i].pos;
        let moved = ((p[0] - b.at[0]) * (p[0] - b.at[0]) + (p[2] - b.at[2]) * (p[2] - b.at[2])).sqrt();
        let fell = b.at[1] - p[1];
        if b.kind == "static" {
            if moved > 0.001 || fell.abs() > 0.001 { faults.push("shifted:" + name); }
            continue;
        }
        n_bodies += 1;
        if fell > 0.01 { came_down += 1; }
        let speed = ((p[0] - q[0]) * (p[0] - q[0]) + (p[1] - q[1]) * (p[1] - q[1]) + (p[2] - q[2]) * (p[2] - q[2])).sqrt() / dt;
        let u = up_of_rotation(now[i].rot); let v = up_of_turn(b.turn);
        let c = u[0] * v[0] + u[1] * v[1] + u[2] * v[2];
        let tilt = (if c > 1.0 { 1.0 } else if c < -1.0 { -1.0 } else { c }).acos() * 180.0 / 3.141592653589793;
        if fell > rules.drop_m + FELL_EXTRA_M { faults.push("fell:" + name); continue; }
        if moved > worst_moved { worst_moved = moved; }
        if tilt > worst_tilt { worst_tilt = tilt; }
        if speed > worst_speed { worst_speed = speed; }
        if fell > worst_fell { worst_fell = fell; }
        if moved > rules.moved_m { faults.push("moved:" + name); }
        if tilt > rules.tilt_deg { faults.push("tilted:" + name); }
        if speed > rules.speed_m_s { faults.push("moving:" + name); }
    }
    faults.sort();

    let expected_faults = [];
    let named = prim_attrs("/World/ExpectedFault", ["moonbase:faults"]);
    let on_purpose = named != () && type_of(named["moonbase:faults"]) == "string";
    if on_purpose { for f in named["moonbase:faults"].split(",") { expected_faults.push(f); } expected_faults.sort(); }
    print("[settle] " + this.bodies.len() + " models, " + n_bodies + " of them bodies, " + came_down + " came down onto their ground; after "
        + rules.seconds + " s the worst moved " + worst_moved + " m, came down " + worst_fell + " m, leans " + worst_tilt + " degrees, moves at "
        + worst_speed + " m/s; faults " + faults + ", expected " + expected_faults);

    let checks = [
        t_true(n_bodies > 0, "the scene has no body to test"),
        t_true(came_down * 2 > n_bodies, "only " + came_down + " of " + n_bodies + " bodies came down onto their ground: physics is not running"),
        t_true(faults.len() == expected_faults.len(), "faults " + faults + ", expected " + expected_faults)
    ];
    for f in expected_faults { checks.push(t_true(faults.contains(f), "the check did not notice " + f)); }
    for f in faults { checks.push(t_true(expected_faults.contains(f), "fault " + f)); }
    this.finish(checks);
}
