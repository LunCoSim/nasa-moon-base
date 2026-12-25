// @timing presentation
// The panel follows the chosen year.
//
// The test reads data/missions.json and data/sites.json itself, presses the
// panel's buttons the way the screen does (the `runtime.ui.action` event) and
// compares what the panel says it lists (its `plan.state` event) and the pins
// the scene shows with what the data says:
//   - on opening, the year is the one the plan was announced in, and the real
//     data raises no problem;
//   - "2027" lists exactly the missions whose year is 2027, in the data's order;
//   - a landing place whose first mission is later than 2027 has its pin hidden,
//     one whose first mission is 2027 or earlier has it shown, and the base,
//     the candidate regions and the craters stay shown;
//   - "up to this year" lists every dated mission up to 2027;
//   - the next year brings the hidden pin back;
//   - a mission that is not in the data is refused with a message, and the list
//     stays as it was.
const TIMEOUT_TICKS = 2400;
const YEAR = 2027;
const CAMERA = "FromAbove";            // the second camera of the plain test scene (tools/build/panel.py)

fn simulation_dependencies(me, ctx) {
    #{ modelica_entities: [], entity_reads: [], entity_writes: [], query_reads: [], required_inputs: [] }
}

fn known(id) { id != () && id > 0 }
fn pin(site) { let name = "" + site; name.replace("-", "_"); find_path("/World/Pins/" + name) }
fn hidden(site) { ("" + get(pin(site), "Visibility")).contains("Hidden") }

fn on_start(me, ctx) {
    this.phase = "read"; this.waited = 0; this.checks = [];
    this.files = ["data/missions.json", "data/sites.json", "data/phases.json"];
    this.texts = []; this.reading = (); this.seen = (); this.sent = false;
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
    report_verdict(this.checks, "PANEL FOLLOWS THE YEAR", "PLAN_PANEL_YEARS");
}

fn same(a, b) {
    if a.len() != b.len() { return false; }
    for i in 0..a.len() { if a[i] != b[i] { return false; } }
    true
}

fn on_tick(me, ctx) {
    if this.phase == "done" { return; }
    this.waited += 1;
    if this.waited > TIMEOUT_TICKS { this.finish("timed out in step '" + this.phase + "'; the panel last said: " + this.seen); return; }

    if this.phase == "read" {
        if this.reading == () {
            try { this.reading = twin_read(this.files[this.texts.len()]); } catch (error) { }
            return;
        }
        let reply = twin_read_result(this.reading);
        if reply == () { return; }
        if !reply.ok { this.finish("cannot read " + this.files[this.texts.len()] + ": " + reply.error); return; }
        this.reading = ();
        this.texts.push(parse_json(reply.text));
        if this.texts.len() < this.files.len() { return; }
        // What the data says, worked out here and not taken from the panel.
        let missions = this.texts[0].missions;
        this.only = []; this.upto = []; this.first = #{};
        for m in missions {
            if m.year == () { continue; }
            if m.year == YEAR { this.only.push(m.id); }
            if m.year <= YEAR { this.upto.push(m.id); }
            if m.site != () && (this.first[m.site] == () || m.year < this.first[m.site]) { this.first[m.site] = m.year; }
        }
        this.landing = []; this.fixed = [];
        for site in this.texts[1].sites {
            if !known(pin(site.id)) { continue; }
            if site.kind == "landing" { this.landing.push(site.id); } else { this.fixed.push(site.id); }
        }
        this.announced = parse_int(this.texts[2].plan.announced.sub_string(0, 4));
        this.texts = [];
        this.phase = "opened";
        return;
    }
    if this.seen == () || this.seen.ready != true {
        if this.seen != () && this.seen.ready == false { this.finish("the panel could not read the plan: " + this.seen.problems); }
        return;
    }
    let seen = this.seen;
    if this.phase == "opened" {
        this.checks.push(t_true(seen.year == this.announced, "the panel opens on the year the plan was announced, " + this.announced + ": " + seen.year));
        this.checks.push(t_true(seen.problems.len() == 0, "the real data raises no problem: " + seen.problems));
        this.checks.push(t_true(this.only.len() > 0 && this.upto.len() > this.only.len(), "the data has missions in " + YEAR + " and before it"));
        this.press("plan.year", "" + YEAR);
        this.phase = "year";
        return;
    }
    if this.phase == "year" {
        if seen.year != YEAR { return; }
        this.checks.push(t_true(same(seen.listed, this.only), "choosing " + YEAR + " lists exactly its missions: panel " + seen.listed + ", data " + this.only));
        let later = 0; let earlier = 0;
        for site in this.landing {
            let first = this.first[site];
            if first == () || first > YEAR {
                later += 1;
                this.later = site;
                this.checks.push(t_true(hidden(site) && seen.pins_hidden.contains(site), "the pin of " + site + " (first mission " + first + ") is hidden in " + YEAR));
            } else {
                earlier += 1;
                this.checks.push(t_true(!hidden(site) && seen.pins_shown.contains(site), "the pin of " + site + " (first mission " + first + ") is shown in " + YEAR));
            }
        }
        this.checks.push(t_true(later > 0 && earlier > 0, "the scene has a pin of each kind to test: " + later + " later, " + earlier + " earlier"));
        for site in this.fixed { this.checks.push(t_true(!hidden(site), "the pin of " + site + " is always shown")); }
        this.checks.push(t_true(this.fixed.len() > 0, "the scene has a pin that belongs to no mission"));
        this.press("plan.mode", "upto");
        this.phase = "upto";
        return;
    }
    if this.phase == "upto" {
        if seen.mode != "upto" { return; }
        this.checks.push(t_true(same(seen.listed, this.upto), "\"up to " + YEAR + "\" lists every dated mission so far: panel " + seen.listed.len() + ", data " + this.upto.len()));
        this.press("plan.year", "" + this.first[this.later]);
        this.phase = "later";
        return;
    }
    if this.phase == "later" {
        if seen.year != this.first[this.later] { return; }
        this.checks.push(t_true(!hidden(this.later), "the pin of " + this.later + " comes back in " + seen.year));
        this.kept = seen.listed;
        this.press("plan.mission", "no-such-mission");
        this.phase = "refused";
        return;
    }
    if this.phase == "refused" {
        this.checks.push(t_true(seen.message.contains("no-such-mission") && seen.chosen == "" && same(seen.listed, this.kept),
            "a mission that is not in the data is refused with a message: " + seen.message));
        // The scene's cameras are offered, without the one the user flies.
        this.checks.push(t_true(seen.cameras.len() == 1 && seen.cameras[0] == CAMERA && seen.camera == "",
            "the panel offers the scene's camera " + CAMERA + " and starts with the user's own: " + seen.cameras + ", '" + seen.camera + "'"));
        this.press("plan.camera", CAMERA);
        this.phase = "camera";
        return;
    }
    if this.phase == "camera" {
        if seen.camera != CAMERA { return; }
        this.press("plan.camera", "NoSuchCamera");
        this.phase = "no camera";
        return;
    }
    if this.phase == "no camera" {
        this.checks.push(t_true(seen.message.contains("NoSuchCamera") && seen.camera == CAMERA,
            "a camera the scene does not have is refused with a message: " + seen.message));
        this.press("plan.camera", "~fly");
        this.phase = "fly";
        return;
    }
    if this.phase == "fly" {
        this.checks.push(t_true(seen.camera == "", "\"Fly freely\" gives the camera back to the user"));
        // This scene is not made for driving: no vehicle is offered, and one that is asked for is refused.
        this.checks.push(t_true(seen.vehicles.len() == 0, "a scene without /World/Drivable offers no vehicle: " + seen.vehicles));
        this.press("plan.drive", "/World/Vehicles/NoSuchRover");
        this.phase = "no vehicle";
        return;
    }
    if this.phase == "no vehicle" {
        this.checks.push(t_true(seen.message.contains("NoSuchRover") && seen.driving == "",
            "a vehicle the scene does not have is refused with a message: " + seen.message));
        this.finish("");
    }
}
