// @timing simulation
// Every wheeled vehicle of the scene drives: forward, back, round on the spot, and stops.
//
// The vehicles stand side by side on a flat floor, each looking along its own
// -Z. Nobody touches them at first: a parked vehicle holds its brake. Then the
// script commands all of them at once, the way a person at the controls does
// (throttle and steer from -1 to 1, or the brake): forward, halt, back, halt,
// round to the right on the spot, stop. It measures each against its own top
// speed, which its component carries (moonbase:speed_m_s). The times and limits
// are data/physics.json's `drive_test`; the builder writes them into the scene,
// on /World/Verification/Drive, because a script that runs with the
// simulation's clock may not read the twin's files. Faults:
//   gone:Name       the vehicle is not in the simulation
//   refused:Name    LunCoSim did not take a command for it
//   wheels:Name     LunCoSim did not make all of its wheels
//   height:Name     parked, its lowest point is more than `height_m` above or below the floor; on terrain
//                   (the scene gives `set_down_m`), it is above where it was set down or more than 0.25 m below its seat
//   creeps:Name     it moved while parked (more than `rest_m` in `settle_s`). Asked only of a vehicle
//                   whose component says the brake holds it (moonbase:parks); docs/PHYSICS.md says why
//   stuck:Name      full throttle moved it less than `least_share_of_speed` of top speed times the time
//   runaway:Name    it went further than `most_share_of_speed` of that
//   veers:Name      with no steering it left its line by more than a quarter of the way it went
//   noreverse:Name  backwards it made less than half the pace it made forwards
//   noturn:Name     full steering to the right turned it less than `turn_deg`, or to the left
//   tipped:Name     it leaned more than `tilt_deg` at some moment, or (on a floor) left the floor
//   rolls:Name      braked, it still moves at the end of a halt (faster than `stop_m_s`)
// A scene of the twin must have no faults. A test scene with a fault put in on
// purpose carries /World/ExpectedFault, moonbase:faults, naming what must be found.
const SETUP = "/World/Verification/Drive";
const KEYS = ["settle_s", "forward_s", "back_s", "turn_s", "stop_s", "least_share_of_speed", "most_share_of_speed", "turn_deg", "tilt_deg", "rest_m", "stop_m_s", "height_m"];
// What the script does one after the other: a name, the rule that gives its length, and the command (throttle, steer, brake).
const STEPS = [["park", "settle_s", 0.0, 0.0, -1.0], ["forward", "forward_s", 1.0, 0.0, 0.0], ["halt", "stop_s", 0.0, 0.0, 1.0],
               ["back", "back_s", -1.0, 0.0, 0.0], ["halt again", "stop_s", 0.0, 0.0, 1.0], ["turn", "turn_s", 0.0, 1.0, 0.0], ["stop", "stop_s", 0.0, 0.0, 1.0]];
const FLOOR_Y = 0.0;                  // the floor of the test scene
const MEASURE_S = 1.0;                // a vehicle's speed after braking is taken over the last second of a halt
const TIMEOUT_TICKS = 12000;
const OFF_FLOOR_M = 0.5;              // once parked, a vehicle's origin may not rise or sink by more than this
const TITLE = "VEHICLES DRIVE";
const CHANNEL = "VEHICLES_DRIVE";

// The script commands the vehicles, each of which is a model of its own in LunCoSim's
// co-simulation: it must say so before it starts.
fn simulation_dependencies(me, ctx) {
    let ids = [];
    let setup = query("QueryUsdPrim", #{ path: SETUP, attrs: ["moonbase:vehicles"] });
    if type_of(setup) == "map" && type_of(setup.attrs) == "map" && type_of(setup.attrs["moonbase:vehicles"]) == "string" {
        for path in setup.attrs["moonbase:vehicles"].split(",") { ids.push(find_path(path)); }
    }
    #{ modelica_entities: ids, entity_reads: ids, entity_writes: [], query_reads: ["QueryUsdPrim"], required_inputs: [] }
}

fn on_start(me, ctx) {
    this.done = false;
    this.waited = 0;
    this.rules = ();
    this.cars = ();
    this.refused = [];
    this.step = -1;
    this.since = 0.0;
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
    if type_of(q) != "map" || type_of(q.children) != "array" { return []; }
    q.children
}

fn leaf(path) {
    let parts = path.split("/");
    parts[parts.len() - 1]
}

// The direction a rotation (x, y, z, w) turns an axis to: its forward (-Z) and its up (+Y).
fn forward_of(q) { [-2.0 * (q[0] * q[2] + q[3] * q[1]), -2.0 * (q[1] * q[2] - q[3] * q[0]), -(1.0 - 2.0 * (q[0] * q[0] + q[1] * q[1]))] }
fn up_of(q) { [2.0 * (q[0] * q[1] - q[3] * q[2]), 1.0 - 2.0 * (q[0] * q[0] + q[2] * q[2]), 2.0 * (q[1] * q[2] + q[3] * q[0])] }

fn pose(car) {
    let id = find_path(car.path);
    if type_of(id) != "i64" || id <= 0 { return (); }
    let p = world_pos(id); let q = world_rotation(id);
    if type_of(p) != "array" || type_of(q) != "array" { return (); }
    #{ id: id, pos: p, fwd: forward_of(q), up: up_of(q) }
}

// How far b is from a along a direction, and how far beside it, on the floor.
fn along(a, b, dir) {
    let dx = b[0] - a[0]; let dz = b[2] - a[2];
    let n = (dir[0] * dir[0] + dir[2] * dir[2]).sqrt();
    let s = (dx * dir[0] + dz * dir[2]) / n;
    #{ along: s, beside: (dx * dir[2] - dz * dir[0]).abs() / n, flat: (dx * dx + dz * dz).sqrt() }
}

// The angle in degrees from heading a to heading b about the upward axis; to the right is positive.
fn turned(a, b) {
    let cross = a[0] * b[2] - a[2] * b[0];
    let dot = a[0] * b[0] + a[2] * b[2];
    atan(cross, dot) * 180.0 / 3.141592653589793
}

// Command every vehicle; the names of those LunCoSim refused.
fn command(cars, throttle, steer, hold) {
    let refused = [];
    for c in cars {
        let id = find_path(c.path);
        if type_of(id) != "i64" || id <= 0 { continue; }
        let r = if hold { brake(id) } else { drive(id, throttle, steer) };
        if type_of(r) != "map" || r.ok != true { print("[drive] " + c.name + " refused the command: " + r); refused.push(c.name); }
    }
    refused
}

fn on_tick(me, ctx) {
    if this.done { return; }
    this.waited += 1;
    if this.waited > TIMEOUT_TICKS { this.finish([t_true(false, "timed out waiting for " + this.waiting_for)]); return; }
    if this.step < 0 {
        let setup = prim_attrs(SETUP, ["moonbase:vehicles", "moonbase:set_down_m"] + KEYS.map(|k| "moonbase:" + k));
        if setup == () || type_of(setup["moonbase:vehicles"]) != "string" { return; }
        // On terrain there is no floor at one height: the scene says from how far above its ground it set each
        // vehicle down (moonbase:set_down_m), and the vehicle is measured against the place the scene gave it.
        this.set_down = if type_of(setup["moonbase:set_down_m"]) == "f64" { setup["moonbase:set_down_m"] } else { () };
        let rules = #{};
        for key in KEYS {
            if type_of(setup["moonbase:" + key]) != "f64" { this.finish([t_true(false, SETUP + " does not give moonbase:" + key)]); return; }
            rules[key] = setup["moonbase:" + key];
        }
        let cars = [];
        for path in setup["moonbase:vehicles"].split(",") {
            let a = prim_attrs(path, ["moonbase:speed_m_s", "moonbase:wheels", "moonbase:parks", "xformOp:translate"]);
            if a == () || type_of(a["moonbase:speed_m_s"]) != "f64" { this.finish([t_true(false, path + " is no vehicle of the twin (no moonbase:speed_m_s)")]); return; }
            cars.push(#{ path: path, name: leaf(path), speed: a["moonbase:speed_m_s"], wheels: a["moonbase:wheels"], parks: a["moonbase:parks"] == true, placed_y: if type_of(a["xformOp:translate"]) == "array" { a["xformOp:translate"][1] } else { 0.0 }, tilt: 0.0, lift: 0.0, rolling: 0.0, yaw: 0.0, seen: true });
        }
        if cars.len() == 0 { this.finish([t_true(false, SETUP + " names no vehicle")]); return; }
        for c in cars { if pose(c) == () { return; } }          // every vehicle must be in the simulation before the clock starts
        for i in 0..cars.len() { cars[i].from = pose(cars[i]); cars[i].start = cars[i].from; }
        this.rules = rules; this.cars = cars;
        this.step = 0; this.since = elapsed_seconds(); this.waiting_for = "the parked vehicles";
        return;
    }
    let rules = this.rules; let cars = this.cars;
    let step = STEPS[this.step]; let name = step[0]; let length = rules[step[1]];
    let t = elapsed_seconds() - this.since;
    let over = t >= length;
    for i in 0..cars.len() {
        let c = cars[i];
        let p = pose(c);
        if p == () { c.seen = false; cars[i] = c; continue; }
        // what must hold all the time: upright, and on the floor once it stands
        let c_up = if p.up[1] > 1.0 { 1.0 } else if p.up[1] < -1.0 { -1.0 } else { p.up[1] };
        let tilt = c_up.acos() * 180.0 / 3.141592653589793;
        if tilt > c.tilt { c.tilt = tilt; }
        if this.step > 0 {
            let lift = (p.pos[1] - c.parked.pos[1]).abs();
            if lift > c.lift { c.lift = lift; }
        }
        if name == "turn" { c.yaw += turned(c.last.fwd, p.fwd); }
        if step[4] > 0.5 && t >= length - MEASURE_S && c.mark == () { c.mark = p; c.mark_t = t; }
        if over {
            if name == "park" {
                c.crept = along(c.start.pos, p.pos, c.start.fwd).flat;
                c.height = if this.set_down == () { p.pos[1] - FLOOR_Y } else { c.placed_y - this.set_down - p.pos[1] };
                c.parked = p;
                let made = 0;
                for k in prim_children(c.path) { if leaf(k).starts_with("Wheel_") { let w = find_path(k); if type_of(w) == "i64" && w > 0 { made += 1; } } }
                c.made = made;
            } else if name == "forward" {
                c.went = along(c.from.pos, p.pos, c.parked.fwd);
            } else if name == "back" {
                c.back = -along(c.from.pos, p.pos, c.parked.fwd).along;
            } else if step[4] > 0.5 && c.mark != () {
                let v = along(c.mark.pos, p.pos, c.parked.fwd).flat / (t - c.mark_t);
                if v > c.rolling { c.rolling = v; }
            }
            c.from = p; c.mark = ();
        }
        c.last = p;
        cars[i] = c;
    }
    this.cars = cars;
    if !over { return; }
    this.step += 1; this.since = elapsed_seconds();
    if this.step < STEPS.len() {
        let next = STEPS[this.step];
        this.refused += command(cars, next[2], next[3], next[4] > 0.5);
        this.waiting_for = "the vehicles to " + next[0];
        return;
    }

    let faults = [];
    for c in cars {
        if !c.seen || c.went == () || c.back == () || c.crept == () { faults.push("gone:" + c.name); continue; }
        let line = c.speed * rules.forward_s;
        let said = "[drive] " + c.name + ": " + c.made + " of " + c.wheels + " wheels, top speed " + c.speed + " m/s";
        said += "; parked it crept " + c.crept + " m (" + (if c.parks { "its brake must hold it" } else { "its brake is known not to hold it" }) + ") and stood " + c.height + " m above the floor";
        said += "; forward " + c.went.along + " m in " + rules.forward_s + " s (" + (c.went.along / line * 100.0) + " % of top speed), " + c.went.beside + " m off its line";
        said += "; back " + c.back + " m in " + rules.back_s + " s; turned " + c.yaw + " degrees to the right in " + rules.turn_s + " s";
        said += "; leaned at most " + c.tilt + " degrees, rose or sank at most " + c.lift + " m; after braking " + c.rolling + " m/s";
        print(said);
        if this.refused.contains(c.name) { faults.push("refused:" + c.name); }
        if c.made != c.wheels { faults.push("wheels:" + c.name); }
        if c.parks && c.crept > rules.rest_m { faults.push("creeps:" + c.name); }
        // On a floor the lowest point is at the floor. On terrain the vehicle comes down onto ground that is not flat
        // under it: it may end up to 0.25 m below the plane it was seated on, and not above where it was set down.
        if this.set_down == () { if c.height.abs() > rules.height_m { faults.push("height:" + c.name); } }
        else if c.height < -this.set_down - rules.height_m || c.height > 0.25 { faults.push("height:" + c.name); }
        if c.went.along < rules.least_share_of_speed * line { faults.push("stuck:" + c.name); }
        else {
            if c.went.along > rules.most_share_of_speed * line { faults.push("runaway:" + c.name); }
            if c.went.beside > 0.25 * c.went.along { faults.push("veers:" + c.name); }
            if c.back < 0.5 * c.went.along * rules.back_s / rules.forward_s { faults.push("noreverse:" + c.name); }
            if c.yaw < rules.turn_deg { faults.push("noturn:" + c.name); }
        }
        if c.tilt > rules.tilt_deg || (this.set_down == () && c.lift > OFF_FLOOR_M) { faults.push("tipped:" + c.name); }
        if c.rolling > rules.stop_m_s { faults.push("rolls:" + c.name); }
    }
    faults.sort();

    let expected = [];
    let named = prim_attrs("/World/ExpectedFault", ["moonbase:faults"]);
    if named != () && type_of(named["moonbase:faults"]) == "string" { for f in named["moonbase:faults"].split(",") { expected.push(f); } expected.sort(); }
    print("[drive] " + cars.len() + " vehicles; faults " + faults + ", expected " + expected);
    let checks = [t_true(faults.len() == expected.len(), "faults " + faults + ", expected " + expected)];
    for f in expected { checks.push(t_true(faults.contains(f), "the drive test did not notice " + f)); }
    for f in faults { checks.push(t_true(expected.contains(f), "fault " + f)); }
    this.finish(checks);
}
