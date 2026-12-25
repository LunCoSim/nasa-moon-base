// @timing presentation
// The panel's vehicle buttons put the user at the wheel, and "Fly freely" gives the vehicle back.
//
// The scene is the one made for driving (sim/scenes/drive.usda). The test presses the panel's buttons the
// way the screen does (the `runtime.ui.action` event), reads what the panel says (its `plan.state` event)
// and holds the "forward" control the way the W key does:
//   - the panel offers every vehicle the scene lists on /World/Drivable, each one a prim that is there,
//     and the scene's cameras;
//   - a press on a vehicle's button makes it the one that is driven and the panel names the keys;
//   - with "forward" held for HOLD_TICKS the vehicle covers at least LEAST_M;
//   - "Fly freely" lets go of it, and LET_GO_TICKS later it moves less than REST_M in REST_TICKS: it has come to rest.
// (That does not show that the brake is back on: this slow vehicle also stops on its motors' drag.)
// A test on the screen's clock has no seconds of the simulation, so times are counted in its own ticks
// (60 to a simulated second in a test run).
const TIMEOUT_TICKS = 3600;
const VEHICLE = "/World/Vehicles/IpexExcavator";      // the slowest that holds its brake: 0.3 m/s
const HOLD_TICKS = 360;
const LEAST_M = 0.6;
const LET_GO_TICKS = 300;
const REST_TICKS = 60;
const REST_M = 0.03;

fn simulation_dependencies(me, ctx) {
    #{ modelica_entities: [], entity_reads: [], entity_writes: [], query_reads: [], required_inputs: [] }
}

fn known(id) { type_of(id) == "i64" && id > 0 }

fn on_start(me, ctx) {
    this.phase = "wait"; this.waited = 0; this.checks = []; this.seen = (); this.sent = false;
    this.since = 0; this.from = (); this.mark = ();
    subscribe("plan.state");
}

fn on_event(me, evt, ctx) {
    if evt.name == "plan.state" { this.seen = evt.value; }
}

fn press(action, key) {
    this.seen = (); this.sent = true;
    emit("runtime.ui.action", #{ action: action, parameters: #{ key: key } });
}

fn finish(problem) {
    if problem != "" { this.checks.push(t_true(false, problem)); }
    this.phase = "done";
    report_verdict(this.checks, "PANEL DRIVES", "PLAN_PANEL_DRIVE");
}

fn hold(held) {
    cmd("SimulateIntent", #{ intent: "forward", held: held, target: find_path(VEHICLE) });
}

fn flat(a, b) { let dx = b[0] - a[0]; let dz = b[2] - a[2]; (dx * dx + dz * dz).sqrt() }

fn on_tick(me, ctx) {
    if this.phase == "done" { return; }
    this.waited += 1;
    if this.waited > TIMEOUT_TICKS { this.finish("timed out in phase '" + this.phase + "'"); return; }
    let id = find_path(VEHICLE);
    if this.phase == "wait" {
        // the scene and the panel are there once the vehicle is; any press makes the panel say its state
        if !known(id) || world_pos(id) == () { return; }
        if this.waited < 120 { return; }
        this.press("plan.camera", "~fly");
        this.phase = "offered";
        return;
    }
    if this.phase == "hold" {
        if this.waited - this.since < HOLD_TICKS { return; }
        let went = flat(this.from, world_pos(id));
        this.checks.push(t_true(went >= LEAST_M, "with forward held for " + HOLD_TICKS + " ticks the vehicle covered " + went + " m (at least " + LEAST_M + ")"));
        this.hold(false);
        this.press("plan.camera", "~fly");
        this.phase = "let go";
        return;
    }
    if this.phase == "rest" {
        if this.waited - this.since < LET_GO_TICKS { return; }
        if this.mark == () { this.mark = world_pos(id); this.mark_t = this.waited; return; }
        if this.waited - this.mark_t < REST_TICKS { return; }
        let moved = flat(this.mark, world_pos(id));
        this.checks.push(t_true(moved <= REST_M, LET_GO_TICKS + " ticks after \"Fly freely\" the vehicle moves " + moved + " m in " + REST_TICKS + " ticks (at most " + REST_M + ")"));
        this.finish("");
        return;
    }
    let seen = this.seen;
    if seen == () {
        if this.phase == "offered" && this.waited % 120 == 0 { this.press("plan.camera", "~fly"); }      // the panel may start after the test
        return;
    }
    if this.phase == "offered" {
        if seen.vehicles.len() == 0 && this.waited < 1200 { this.press("plan.camera", "~fly"); return; }
        let listed = query("QueryUsdPrim", #{ path: "/World/Drivable", attrs: ["moonbase:vehicles"] });
        let paths = if type_of(listed) == "map" && type_of(listed.attrs) == "map" && type_of(listed.attrs["moonbase:vehicles"]) == "string" { listed.attrs["moonbase:vehicles"].split(",") } else { [] };
        let offered = [];
        let missing = [];
        for v in seen.vehicles { offered.push(v[0]); if !known(find_path(v[0])) { missing.push(v[0]); } }
        let same = offered.len() == paths.len() && paths.len() > 0;
        if same { for i in 0..paths.len() { if paths[i] != offered[i] { same = false; } } }
        this.checks.push(t_true(same, "the panel offers the " + paths.len() + " vehicles the scene lists: " + offered.len()));
        this.checks.push(t_true(missing.len() == 0, "every offered vehicle is in the scene; missing: " + missing));
        this.checks.push(t_true(seen.cameras.len() > 0 && seen.driving == "", "the scene's cameras are offered and nothing is driven yet: " + seen.cameras));
        this.from = world_pos(id);
        this.press("plan.drive", VEHICLE);
        this.phase = "taken";
        return;
    }
    if this.phase == "taken" {
        this.checks.push(t_true(seen.driving == VEHICLE && seen.message.contains("W and S"),
            "a press on its button makes the vehicle the one that is driven and names the keys: '" + seen.driving + "', " + seen.message));
        this.hold(true);
        this.since = this.waited;
        this.phase = "hold";
        return;
    }
    if this.phase == "let go" {
        this.checks.push(t_true(seen.driving == "", "\"Fly freely\" lets go of the vehicle: '" + seen.driving + "'"));
        this.since = this.waited;
        this.phase = "rest";
        return;
    }
}
