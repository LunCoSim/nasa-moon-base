// @timing presentation
// A mission whose site is in no file is reported, not hidden and not fatal.
//
// The scene makes the panel read sim/scenes/tests/panel_bad_missions.json: the
// real missions plus one, "test-unknown-site", that goes to "no-such-site"
// (tools/build/panel.py writes it). The panel must say so when it opens, still
// list the mission, and say there is no pin when it is chosen.
const TIMEOUT_TICKS = 2400;
const MISSION = "test-unknown-site";
const SITE = "no-such-site";

fn simulation_dependencies(me, ctx) {
    #{ modelica_entities: [], entity_reads: [], entity_writes: [], query_reads: [], required_inputs: [] }
}

fn on_start(me, ctx) {
    this.phase = "opened"; this.waited = 0; this.checks = []; this.seen = ();
    subscribe("plan.state");
}

fn on_event(me, evt, ctx) {
    if evt.name == "plan.state" { this.seen = evt.value; }
}

fn press(action, key) {
    this.seen = ();
    emit("runtime.ui.action", #{ action: action, parameters: #{ key: key } });
}

fn finish(problem) {
    if problem != "" { this.checks.push(t_true(false, problem)); }
    this.phase = "done";
    report_verdict(this.checks, "PANEL REPORTS AN UNKNOWN SITE", "PLAN_PANEL_SITE");
}

fn on_tick(me, ctx) {
    if this.phase == "done" { return; }
    this.waited += 1;
    if this.waited > TIMEOUT_TICKS { this.finish("timed out in step '" + this.phase + "'; the panel last said: " + this.seen); return; }
    if this.seen == () { return; }
    let seen = this.seen;
    if this.phase == "opened" {
        if seen.ready != true { this.finish("the panel could not read the plan: " + seen.problems); return; }
        let named = 0;
        for problem in seen.problems { if problem.contains(SITE) && problem.contains("data/sites.json") { named += 1; } }
        this.checks.push(t_true(named == 1 && seen.problems.len() == 1, "the panel reports the unknown site, and nothing else: " + seen.problems));
        this.checks.push(t_true(seen.message.contains(SITE), "the report is on the screen: " + seen.message));
        this.press("plan.year", "2027");
        this.phase = "listed";
        return;
    }
    if this.phase == "listed" {
        if seen.year != 2027 { return; }
        this.checks.push(t_true(seen.listed.contains(MISSION), "the mission is still listed"));
        this.checks.push(t_true(!seen.pins_shown.contains(SITE) && !seen.pins_hidden.contains(SITE), "no pin is made up for it"));
        this.press("plan.mission", MISSION);
        this.phase = "chosen";
        return;
    }
    if this.phase == "chosen" {
        if seen.chosen != MISSION { return; }
        this.checks.push(t_true(seen.pin_note.contains(SITE) && seen.pin_note.contains("no pin"), "choosing it says there is no pin: " + seen.pin_note));
        this.finish("");
    }
}
