// @timing presentation
// The panel of the Moon Base Plan twin: the years, who goes where, the three
// phases, and the views. It shows facts and moves the camera; it changes nothing
// in the scene's files.
//
// Every fact comes from data/ each time a scene opens: missions.json,
// sites.json, agencies.json and phases.json are read here, and
// ui/panel_index.json (made by tools/build/panel.py) gives each source its
// number in docs/REFERENCES.md and each piece of hardware its name.
//
// A scene gets the panel from one prim that runs this script: see
// `program()` in tools/build/panel.py and docs/PANEL.md.

const NS = "plan";                 // the surface's namespace in ui/runtime_surfaces.json
const PINS = "/World/Pins/";       // a site's pin is PINS + its id with hyphens turned into underscores
const FIRST_YEAR = 2025;           // earlier years share the button "before"
const MOON = "sim/scenes/moon.usda";
// The missions with one broken record, made by tools/build/panel.py; a test scene asks for it
// with `lunco:param:test_missions = 1`.
const TEST_MISSIONS = "sim/scenes/tests/panel_bad_missions.json";
const VIEWS = [
    [MOON, "Whole Moon"],
    ["sim/scenes/south_pole.usda", "South pole"],
    ["sim/scenes/base_phase1.usda", "Base 1"],
    ["sim/scenes/base_phase2.usda", "Base 2"],
    ["sim/scenes/base_phase3.usda", "Base 3"],
    ["sim/scenes/hardware.usda", "Hardware"],
    ["sim/scenes/drive.usda", "Drive"]
];
const AVATAR = "/World/Avatar";           // the camera the user flies, in every scene of the twin
const FLY = "~fly";                       // the key of "Fly freely": no camera can have this name, and a row needs a key that is not empty
const DRIVABLE = "/World/Drivable";       // where a scene lists the vehicles a person can drive

// `find_path` gives -1 for a prim that is not there.
fn known(id) { id != () && id > 0 }

fn hex2(v) {
    let n = (v.to_float() * 255.0).round().to_int();
    if n < 0 { n = 0; }
    if n > 255 { n = 255; }
    let digits = "0123456789abcdef";
    digits.sub_string(n / 16, 1) + digits.sub_string(n % 16, 1)
}
// A colour of data/ ([r, g, b] from 0 to 1) as the stylesheet writes it.
fn hex(c) { "#" + hex2(c[0]) + hex2(c[1]) + hex2(c[2]) }

fn pin_name(id) { let name = "" + id; name.replace("-", "_"); name }

fn status_color(status) {
    if status == "landed" || status == "flown" { return "var(--ok-color)"; }
    if status == "failed" || status == "cancelled" { return "var(--danger-color)"; }
    if status == "in-flight" { return "var(--accent-color)"; }
    if status == "proposed" { return "var(--muted-color)"; }
    "var(--text-color)"
}

fn degrees(value, positive, negative) {
    let v = value.to_float();
    "" + ((v.abs() * 100.0).round() / 100.0) + "° " + (if v < 0.0 { negative } else { positive })
}

fn position_words(position) {
    if position == "published" { return "a source gives these coordinates"; }
    if position == "feature" { return "the centre of the named crater or mountain"; }
    if position == "estimated" { return "read off a published map"; }
    "" + position
}

fn joined(list, empty) {
    if list == () || list.len() == 0 { return empty; }
    let out = "";
    for item in list { out += (if out == "" { "" } else { "; " }) + item; }
    out
}

fn plural(n, one, many) { "" + n + " " + (if n == 1 { one } else { many }) }

// Is this mission listed for the chosen year? Year 0 is "no date"; years before
// FIRST_YEAR are one button.
fn listed(m, year, mode) {
    if year == 0 { return m.year == (); }
    if m.year == () { return false; }
    if mode == "upto" || year < FIRST_YEAR { return m.year <= year; }
    m.year == year
}

// "LandingZone" as "Landing zone".
fn spaced(name) {
    let out = "";
    let first = true;
    for c in ("" + name).chars() {
        let s = "" + c;
        if !first && s == s.to_upper() && s != s.to_lower() { out += " " + s.to_lower(); } else { out += s; }
        first = false;
    }
    out
}

// The cameras the open scene has, by name, without the one the user flies.
fn scene_cameras() {
    let out = [];
    let world = query("QueryUsdPrim", #{ path: "/World", attrs: [], children: true });
    if type_of(world) != "map" || type_of(world.children) != "array" { return out; }
    for path in world.children {
        let q = query("QueryUsdPrim", #{ path: path, attrs: [] });
        if type_of(q) != "map" || q.type_name != "Camera" { continue; }
        let parts = path.split("/");
        let name = parts[parts.len() - 1];
        if name != "Avatar" && name != "AShot" { out.push(name); }
    }
    out
}

// The vehicles of the scene that can be driven: [[prim path, name], ...]. The scene's builder lists them on
// /World/Drivable; a scene without that prim has none.
fn scene_vehicles() {
    let out = [];
    let q = query("QueryUsdPrim", #{ path: DRIVABLE, attrs: ["moonbase:vehicles", "moonbase:names"] });
    if type_of(q) != "map" || type_of(q.attrs) != "map" || type_of(q.attrs["moonbase:vehicles"]) != "string" { return out; }
    let paths = q.attrs["moonbase:vehicles"].split(",");
    let names = if type_of(q.attrs["moonbase:names"]) == "string" { q.attrs["moonbase:names"].split("|") } else { [] };
    for i in 0..paths.len() {
        let parts = paths[i].split("/");
        out.push([paths[i], if i < names.len() { names[i] } else { spaced(parts[parts.len() - 1]) }]);
    }
    out
}

// Put the camera the user flies where a camera of the scene stands, looking the same way, and look through it:
// the user goes on from the view they had.
fn stand_at(name) {
    let c = find_path("/World/" + name);
    if known(c) { cmd("MoveAvatarToCamera", #{ camera: c }); } else { cmd("ObserveAvatar", #{}); }
}

// Give the vehicle that is driven back: the user's camera is free again, and the vehicle holds its brake.
// LunCoSim does not put a brake back by itself when control is given up.
fn let_go() {
    if this.driving == "" { return; }
    let avatar = find_path(AVATAR);
    if known(avatar) { cmd("ReleaseControlSource", #{ source: avatar }); }
    let id = find_path(this.driving);
    if known(id) { brake(id); }
    this.driving = "";
}

fn chip(key, label, action, active, enabled, count) {
    #{ key: key, label: label, action: action, count: if count == "" { " " } else { count },
       count_display: if count == "" { "none" } else { "flex" },
       chip_bg: if active { "var(--accent-color)" } else { "var(--button-background)" },
       chip_fg: if active { "var(--active-text-color)" } else if enabled { "var(--text-color)" } else { "var(--muted-color)" } }
}

fn texts(map) {
    let out = #{};
    for name in map.keys() { out[name] = #{ Text: "" + map[name] }; }
    out
}

fn put(map) { cmd("SetRuntimeUiValues", #{ namespace: NS, values: texts(map) }) }
fn rows(source, items) { cmd("SetRuntimeUiDataSource", #{ namespace: NS, source: source, items: items }) }

// The open scene's path in the twin, such as "sim/scenes/moon.usda".
fn scene_path() {
    let open = query("ListOpenDocuments", #{});
    if open == () || open.open_documents == () { return ""; }
    for document in open.open_documents {
        if document.active != true || document.kind != "usd" || document.origin == () { continue; }
        let path = "" + document.origin.path;
        let at = path.index_of("sim/scenes/");
        return if at < 0 { path } else { path.sub_string(at) };
    }
    ""
}

fn on_start(me, ctx) {
    this.ready = false;
    this.scene = scene_path();
    this.pin_distance = param(me, "pin_distance_m", 12000.0);
    this.pin_pitch = param(me, "pin_pitch_deg", -35.0);
    // More than 0 on the whole Moon: the scene is a globe of this radius whose top
    // touches the scene's origin, and the camera looks straight down on a pin.
    this.globe = param(me, "globe_radius_m", 0.0);
    // What to read, one file at a time: [name, path, most bytes, is it data].
    // A view is only asked whether it exists: a scene that is not built yet is
    // said so, not opened.
    this.queue = [
        ["missions", if param(me, "test_missions", 0.0) > 0.5 { TEST_MISSIONS } else { "data/missions.json" }, 0, true],
        ["sites", "data/sites.json", 0, true], ["agencies", "data/agencies.json", 0, true],
        ["phases", "data/phases.json", 0, true], ["index", "ui/panel_index.json", 0, true]
    ];
    for view in VIEWS { this.queue.push([view[0], view[0], 64, false]); }
    this.reading = (); this.data = #{}; this.exists = #{};
    this.year = 0; this.pin_year = 0; this.mode = "year"; this.tab = "missions"; this.chosen = ""; this.phase = 1;
    this.message = ""; this.problems = []; this.pin_note = "";
    this.cameras = []; this.camera = "";
    this.vehicles = []; this.driving = "";
    this.shown = []; this.hidden = []; this.absent = [];
    subscribe("runtime.ui.action");
    // What was chosen in the scene before this one. The screen's values live in the
    // window and outlive a scene; the answer comes a frame or two later.
    this.kept = cmd("InspectRuntimeUiValues", #{ namespace: NS }).id;
    this.kept_wait = 0;
    put(#{ scene_label: "Reading the plan" });
}

fn task(me, ctx) {
    seq([wait_until(Fn("loaded")), once(Fn("begin"))])
}

// Read the next file; true once every file has been read or refused. The whole
// state of a script may hold 64 KiB of text, so a file's text is turned into
// values at once and never kept.
fn loaded(me) {
    if this.reading != () {
        let reply = twin_read_result(this.reading);
        if reply == () { return false; }
        this.reading = ();
        let item = this.queue.remove(0);
        if !item[3] {
            this.exists[item[1]] = reply.ok || !("" + reply.error).contains("does not exist");
        } else if !reply.ok {
            this.problems.push("Cannot read " + item[1] + ": " + reply.error);
        } else {
            try { this.data[item[0]] = parse_json(reply.text); }
            catch (error) { this.problems.push(item[1] + " is not valid JSON: " + error); }
        }
    }
    if this.queue.len() == 0 {
        this.kept_wait += 1;
        return this.kept == () || command_result(this.kept).status != "pending" || this.kept_wait > 20;
    }
    let next = this.queue[0];
    // The twin has few read workers: when they are busy, ask again on the next frame.
    try { this.reading = if next[2] > 0 { twin_read(next[1], next[2]) } else { twin_read(next[1]) }; }
    catch (error) { this.reading = (); }
    false
}

fn begin(me) {
    let data = this.data;
    this.data = #{};
    if this.problems.len() > 0 {
        put(#{ scene_label: "The plan could not be read", message: joined(this.problems, ""), message_display: "flex",
               page_missions: "none", page_card: "none", page_phases: "none", page_legend: "none" });
        emit("plan.state", #{ ready: false, problems: this.problems });
        return;
    }
    this.flights = data.missions.missions;
    this.sites = #{};
    for site in data.sites.sites { this.sites[site.id] = site; }
    this.agencies = data.agencies.agencies;
    this.groups = data.agencies.groups;
    this.phases = data.phases.phases;
    this.plan = data.phases.plan;
    this.refs = data.index.references;
    this.hardware = data.index.hardware;
    this.kinds = data.index.kinds;

    this.last_year = FIRST_YEAR;
    for phase in this.phases { if phase.to > this.last_year { this.last_year = phase.to; } }
    for m in this.flights {
        if m.year != () && m.year > this.last_year { this.last_year = m.year; }
        if m.site != () && this.sites[m.site] == () {
            this.problems.push("Mission '" + m.name + "' names the site '" + m.site + "', which is not in data/sites.json");
        }
        for who in m.who {
            if this.agencies[who] == () { this.problems.push("Mission '" + m.name + "' names '" + who + "', which is not in data/agencies.json"); }
        }
        for key in m.sources {
            if this.refs[key] == () { this.problems.push("Mission '" + m.name + "' names the source '" + key + "', which has no number: run python3 tools/build/panel.py"); }
        }
    }
    // Start on the year the plan was announced, which is this year.
    this.year = parse_int(this.plan.announced.sub_string(0, 4));
    this.pin_year = this.year;

    // What was chosen in the scene before this one: asked of the window, or read
    // from this program's own world where there is no window.
    let kept = get_exposure(NS, "state");
    let answer = if this.kept == () { #{ ok: false } } else { command_result(this.kept) };
    if answer.ok == true && answer.data != () && answer.data.values != () && answer.data.values.state != () { kept = answer.data.values.state; }
    if kept != () && ("" + kept).contains("|") {
        let parts = ("" + kept).split("|");
        if parts.len() >= 7 {
            this.year = parse_int(parts[0]); this.pin_year = parse_int(parts[1]); this.mode = parts[2];
            this.tab = parts[3]; this.chosen = parts[4]; this.phase = parse_int(parts[5]);
            if parts[6] == "fly" && this.chosen != "" { this.fly(); }
        }
    }
    this.ready = true;
    this.legend();
    this.render();
}

fn find_mission(id) {
    for m in this.flights { if m.id == id { return m; } }
    ()
}

fn group_color(who) {
    if who.len() == 0 { return "var(--text-color)"; }
    let agency = this.agencies[who[0]];
    if agency == () || this.groups[agency.group] == () { return "var(--text-color)"; }
    hex(this.groups[agency.group].color)
}

fn who_names(who) {
    let names = [];
    for id in who { names.push(if this.agencies[id] == () { "" + id } else { this.agencies[id].name }); }
    let out = "";
    for name in names { out += (if out == "" { "" } else { ", " }) + name; }
    if out == "" { "not named" } else { out }
}

fn where_text(m) {
    if m.site != () {
        if this.sites[m.site] == () { return "'" + m.site + "' is not in data/sites.json"; }
        return this.sites[m.site].name;
    }
    if m.region == () || m.region == "" { "No site published" } else { m.region }
}

fn year_label(year) {
    if year == 0 { return "No date"; }
    if year < FIRST_YEAR { return "Before " + FIRST_YEAR; }
    "" + year
}

fn source_rows(keys) {
    let out = [];
    for key in keys {
        let ref = this.refs[key];
        if ref == () { out.push(#{ key: key, mark: "[?]", text: key + " (not in ui/panel_index.json)", mark_color: "var(--danger-color)" }); continue; }
        out.push(#{ key: key, mark: "[" + ref.n + "]", text: ref.publisher + ", " + ref.title, mark_color: "var(--accent-color)" });
    }
    out
}

// The legend never changes.
fn legend() {
    let items = [];
    for id in this.groups.keys() { items.push(#{ key: id, text: this.groups[id].name, mark_color: hex(this.groups[id].color), order: this.groups[id].name }); }
    let order = ["usa", "china", "india", "japan", "europe", "russia", "other"];
    let sorted = [];
    for id in order { for item in items { if item.key == id { sorted.push(item); } } }
    for item in items { if !order.contains(item.key) { sorted.push(item); } }
    for kind in this.kinds { sorted.push(#{ key: "kind-" + kind.id, text: kind.name, mark_color: hex(kind.color) }); }
    rows("legend", sorted);
}

// Show or hide each pin for the chosen year. Places that belong to no mission
// (the base, candidate regions, craters and mountains) are always shown.
fn pins() {
    let reached = #{};
    for m in this.flights {
        if m.site != () && m.year != () && m.year <= this.pin_year { reached[m.site] = true; }
    }
    let batches = []; let shown = []; let hidden = []; let absent = [];
    for id in this.sites.keys() {
        let pin = find_path(PINS + pin_name(id));
        if !known(pin) { absent.push(id); continue; }
        let on = this.sites[id].kind != "landing" || reached[id] == true;
        if on { shown.push(id); } else { hidden.push(id); }
        batches.push(#{ target: pin, writes: [#{ property: "visibility", value: if on { "Clear" } else { #{ Bool: #{ value: false } } } }] });
    }
    this.shown = shown; this.hidden = hidden; this.absent = absent;
    if batches.len() == 0 { return; }
    let reply = cmd("SetSceneView", #{ batches: batches });
    if reply.ok == false { this.message = "The pins could not be shown or hidden: " + reply.error; }
}

// Move the camera to the chosen mission's pin, or say why not.
fn fly() {
    let m = this.find_mission(this.chosen);
    this.pin_note = "";
    if m == () { return; }
    if m.site == () { this.pin_note = "No site is published, so there is no pin to go to."; return; }
    let site = this.sites[m.site];
    if site == () { this.pin_note = "The site '" + m.site + "' is not in data/sites.json, so there is no pin."; return; }
    let pin = find_path(PINS + pin_name(m.site));
    if !known(pin) {
        this.pin_note = site.name + " is not on this map." + (if this.scene != MOON { " Press \"Show on the whole Moon\"." } else { "" });
        return;
    }
    let at = world_pos(pin);
    if at == () { this.pin_note = "The pin of " + site.name + " has no position yet."; return; }
    cmd("ObserveAvatar", #{});
    this.camera = "";
    // The pivot camera stops 2 km out unless told otherwise; the maps are far larger.
    let reply = ();
    if this.globe > 0.0 {
        // Stand on the line from the globe's centre through the pin, whichever side it is on.
        let n = [at[0], at[1] + this.globe, at[2]];
        let len = sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]);
        let pitch = max(-85.0, min(85.0, asin(-n[1] / len).to_degrees()));
        cmd("SetPivotCameraLimits", #{ max_distance_m: this.pin_distance * 8.0, min_pitch_deg: -89.0, max_pitch_deg: 89.0 });
        reply = cmd("SetPivotCamera", #{ pivot: at, distance_m: this.pin_distance, yaw_deg: atan(n[0], n[2]).to_degrees(), pitch_deg: pitch, duration_s: 1.5 });
    } else {
        cmd("SetPivotCameraLimits", #{ max_distance_m: this.pin_distance * 8.0 });
        reply = cmd("SetPivotCamera", #{ pivot: at, distance_m: this.pin_distance, pitch_deg: this.pin_pitch, duration_s: 1.5 });
    }
    this.pin_note = if reply.ok == false { "The camera could not move to the pin: " + reply.error } else { "The camera is at the pin of " + site.name + "." };
}

fn open(path) {
    if this.exists[path] != true { this.message = path + " is not built yet."; return; }
    if path == this.scene { this.message = "This is the view you are in."; return; }
    let reply = cmd("OpenTwinScene", #{ twin_id: query("ReadActiveTwinContract", #{}).twin_id, relative_path: path });
    if reply.ok == false { this.message = "Could not open " + path + ": " + reply.error; }
}

fn render() {
    // Views.
    let views = [];
    let scene_name = "";
    for view in VIEWS {
        if view[0] == this.scene { scene_name = view[1]; }
        views.push(chip(view[0], view[1], "plan.view", view[0] == this.scene, this.exists[view[0]] == true, ""));
    }
    rows("views", views);

    // The cameras of this scene: a press looks through one; "Fly freely" gives the camera back to the user.
    let cams = [];
    if this.cameras.len() == 0 {                                        // the scene may load after the panel
        this.cameras = scene_cameras();
        // A scene without a camera of its own for the user (the gallery) would start wherever LunCoSim puts one:
        // so far back that the whole floor is in view and the models are a dot. Start looking through the scene's
        // first camera; "Fly freely" then lets the user go on from there. (The user's camera cannot be moved
        // there now: LunCoSim makes it after the scene, and says "no local avatar to move" before that.)
        if this.cameras.len() > 0 && !known(find_path(AVATAR)) {
            cmd("SetActiveCamera", #{ name: this.cameras[0] });
            this.camera = this.cameras[0];
        }
    }
    if this.cameras.len() > 0 {
        cams.push(chip(FLY, "Fly freely", "plan.camera", this.camera == "", true, ""));
        for name in this.cameras { cams.push(chip(name, spaced(name), "plan.camera", this.camera == name, true, "")); }
    }
    rows("cameras", cams);

    // The vehicles of the scene that can be driven: a press puts you at the wheel.
    let drives = [];
    if this.vehicles.len() == 0 { this.vehicles = scene_vehicles(); }
    for v in this.vehicles { drives.push(chip(v[0], v[1], "plan.drive", this.driving == v[0], true, "")); }
    rows("vehicles", drives);

    // Years, each with how many missions it has.
    let years = [];
    let before = 0; let undated = 0; let per_year = #{};
    for m in this.flights {
        if m.year == () { undated += 1; }
        else if m.year < FIRST_YEAR { before += 1; }
        else { let k = "" + m.year; per_year[k] = (if per_year[k] == () { 0 } else { per_year[k] }) + 1; }
    }
    years.push(chip("" + (FIRST_YEAR - 1), "before", "plan.year", this.year == FIRST_YEAR - 1, before > 0, "" + before));
    for y in FIRST_YEAR..=this.last_year {
        let n = if per_year["" + y] == () { 0 } else { per_year["" + y] };
        years.push(chip("" + y, "" + y, "plan.year", this.year == y, n > 0, "" + n));
    }
    if undated > 0 { years.push(chip("0", "no date", "plan.year", this.year == 0, true, "" + undated)); }
    rows("years", years);
    rows("modes", [chip("year", "Only this year", "plan.mode", this.mode == "year", true, ""),
                   chip("upto", "Up to this year", "plan.mode", this.mode == "upto", true, "")]);

    // The missions of the chosen year.
    let items = []; let ids = []; let tally = #{}; let with_site = 0;
    for m in this.flights {
        if !listed(m, this.year, this.mode) { continue; }
        ids.push(m.id);
        tally[m.status] = (if tally[m.status] == () { 0 } else { tally[m.status] }) + 1;
        if m.site != () && this.sites[m.site] != () { with_site += 1; }
        items.push(#{ key: m.id, name: m.name, status: m.status, when: m.date, who: this.who_names(m.who),
            lander: if m.lander_name == () || m.lander_name == "" { "none named" } else { m.lander_name },
            where: this.where_text(m), who_color: this.group_color(m.who), status_color: status_color(m.status),
            row_bg: if m.id == this.chosen { "var(--highlight-color)" } else { "var(--panel-inner)" } });
    }
    rows("missions", items);
    let label = if this.mode == "upto" && this.year >= FIRST_YEAR { "Up to " + this.year } else { this.year_label(this.year) };
    let summary = label + ": ";
    if ids.len() == 0 { summary += "no mission in the data."; }
    else {
        let parts = "";
        for status in ["landed", "flown", "in-flight", "failed", "cancelled", "planned", "proposed"] {
            if tally[status] != () { parts += (if parts == "" { "" } else { ", " }) + tally[status] + " " + status; }
        }
        summary += plural(ids.len(), "mission", "missions") + " (" + parts + "). " + with_site + " of " + ids.len() + " "
            + (if with_site == 1 { "has" } else { "have" }) + " a published site.";
    }
    rows("tabs", [chip("missions", "Missions (" + ids.len() + ")", "plan.tab", this.tab == "missions" || this.tab == "card", true, ""),
                  chip("phases", "Phases", "plan.tab", this.tab == "phases", true, ""),
                  chip("legend", "Colours", "plan.tab", this.tab == "legend", true, "")]);

    // The phases.
    let phase_chips = []; let phase = ();
    for p in this.phases {
        phase_chips.push(chip("" + p.id, "Phase " + p.id, "plan.phase", p.id == this.phase, true, p.from + " to " + p.to));
        if p.id == this.phase { phase = p; }
    }
    rows("phases", phase_chips);

    let values = #{
        scene_label: if scene_name == "" { this.scene.replace("sim/scenes/", "") } else { scene_name },
        summary: summary,
        page_missions: if this.tab == "missions" { "flex" } else { "none" },
        page_card: if this.tab == "card" { "flex" } else { "none" },
        page_phases: if this.tab == "phases" { "flex" } else { "none" },
        page_legend: if this.tab == "legend" { "flex" } else { "none" },
        back_label: "Back to the list",
        legend_note: "A mission takes the colour of the first organisation named. A pin takes the colour of the missions that go to it. A pin of a landing place appears in the year of the first mission that goes there.",
        state: this.state("stay")
    };

    if phase != () {
        let delivers = []; let n = 0;
        for d in phase.delivers {
            n += 1;
            let name = if this.hardware[d.hardware] == () { "" + d.hardware } else { this.hardware[d.hardware] };
            delivers.push(#{ key: "" + n, mark: if d.count == () { "-" } else { "" + d.count + " x" },
                text: name + (if d.note == () || d.note == "" { "" } else { ": " + d.note }) + (if d.count == () { " (NASA gives no number)" } else { "" }),
                mark_color: "var(--text-color)" });
        }
        rows("delivers", delivers);
        let criteria = []; n = 0;
        if phase.goals != () && phase.goals.len() > 0 {            // NASA's goals of the phase, each with what shows it is met
            for g in phase.goals { n += 1; criteria.push(#{ key: "" + n, mark: "" + g.id, text: g.name + ": " + joined(g.criteria, "no criterion given"), mark_color: "var(--muted-color)" }); }
        } else {
            for c in phase.criteria { n += 1; criteria.push(#{ key: "" + n, mark: "" + n + ".", text: c, mark_color: "var(--muted-color)" }); }
        }
        rows("criteria", criteria);
        rows("phase_sources", this.source_rows(phase.sources));
        let base = "sim/scenes/base_phase" + phase.id + ".usda";
        values.phase_title = "Phase " + phase.id + ": " + phase.name;
        values.phase_years = "" + phase.from + " to " + phase.to + ". " + phase.dates_note;
        values.phase_goal = if phase.definition == () { phase.goal } else { phase.definition + " " + phase.goal };
        values.phase_crew = phase.crew;
        values.phase_traffic = "" + phase.launches + " launches, " + phase.landings + " landings, " + phase.payload_to_surface_kg + " kg to the surface";
        values.phase_landers = phase.lander_capability;
        values.phase_also = joined(phase.also, "nothing else listed");
        values.phase_base = if this.exists[base] != true { "The base at Phase " + phase.id + " is not built yet" }
            else if base == this.scene { "This is the base at Phase " + phase.id } else { "Show the base at Phase " + phase.id };
    }
    values.plan_line = this.plan.name + ", announced " + this.plan.announced + " by " + this.plan.by + ". " + this.plan.totals.launches + " launches, "
        + this.plan.totals.landings + " landings and about " + this.plan.totals.payload_to_surface_t + " t to the surface in all. " + this.plan.pace.text + " " + this.plan.site.text;

    // The chosen mission.
    let m = if this.chosen == "" { () } else { this.find_mission(this.chosen) };
    if m != () {
        let site = if m.site == () { () } else { this.sites[m.site] };
        values.card_name = m.name;
        values.card_who = this.who_names(m.who);
        values.card_who_color = this.group_color(m.who);
        values.card_status = m.status;
        values.card_status_color = status_color(m.status);
        values.card_date = m.date;
        values.card_type = m.type;
        values.card_lander = if m.lander_name == () || m.lander_name == "" { "none named" } else { m.lander_name };
        values.card_rocket = if m.launch_vehicle == () || m.launch_vehicle == "" { "not given" } else { m.launch_vehicle };
        values.card_where = this.where_text(m);
        values.card_place = if site == () { "No site published" }
            else { degrees(site.lat, "N", "S") + ", " + degrees(site.lon, "E", "W") + " (" + position_words(site.position) + "). " + site.note };
        values.card_phase = if m.phase == () { "NASA does not count it in a Moon Base phase" } else { "NASA counts it in Phase " + m.phase };
        values.card_crew = joined(m.crew, "no crew");
        values.card_payloads = joined(m.payloads, "nothing listed");
        values.card_note = if m.note == () || m.note == "" { "none" } else { m.note };
        values.card_pin = this.pin_note;
        let elsewhere = site != () && !known(find_path(PINS + pin_name(m.site))) && this.scene != MOON;
        values.card_goto = if elsewhere { "Show on the whole Moon" } else { "Go to the place" };
        values.card_goto_display = if site == () { "none" } else { "flex" };
        rows("sources", this.source_rows(m.sources));
    }

    this.pins();
    let message = this.message;
    if this.problems.len() > 0 {
        message += (if message == "" { "" } else { " " }) + this.problems[0]
            + (if this.problems.len() > 1 { " (and " + (this.problems.len() - 1) + " more)" } else { "." });
    }
    values.message = if message == "" { "-" } else { message };
    values.message_display = if message == "" { "none" } else { "flex" };
    put(values);

    // For tests and other scripts: subscribe("plan.state").
    emit("plan.state", #{ ready: true, scene: this.scene, year: this.year, mode: this.mode, tab: this.tab,
        chosen: this.chosen, phase: this.phase, listed: ids, summary: summary, pins_shown: this.shown,
        pins_hidden: this.hidden, pins_absent: this.absent, problems: this.problems, message: message, pin_note: this.pin_note,
        cameras: this.cameras, camera: this.camera, vehicles: this.vehicles, driving: this.driving });
}

// What is chosen, as one text: the next scene's panel starts from it.
fn state(then) {
    let parts = ["" + this.year, "" + this.pin_year, this.mode, this.tab, this.chosen, "" + this.phase, then];
    let out = "";
    for part in parts { out += (if out == "" { "" } else { "|" }) + part; }
    out
}

// "Go to the place": here if the pin is on this map, else on the whole Moon, which has every pin.
fn go_to_place() {
    let m = this.find_mission(this.chosen);
    let here = m == () || m.site == () || this.sites[m.site] == () || known(find_path(PINS + pin_name(m.site)));
    if here || this.scene == MOON { this.fly(); return; }
    if this.exists[MOON] == true {
        this.tab = "card";
        put(#{ state: this.state("fly") });
    }
    this.open(MOON);
}

fn on_event(me, evt, ctx) {
    if evt.name != "runtime.ui.action" || !this.ready { return; }
    let action = "" + evt.value.action;
    if !action.starts_with("plan.") { return; }
    let key = "";
    if evt.value.parameters != () && evt.value.parameters.key != () { key = "" + evt.value.parameters.key; }
    this.message = "";
    switch action {
        "plan.year" => {
            this.year = parse_int(key);
            if this.year != 0 { this.pin_year = this.year; }
            this.tab = "missions";
        }
        "plan.mode" => { this.mode = key; this.tab = "missions"; }
        "plan.tab" => { this.tab = key; }
        "plan.phase" => { this.phase = parse_int(key); this.tab = "phases"; }
        "plan.mission" => {
            let m = this.find_mission(key);
            if m == () { this.message = "No mission '" + key + "' in the data."; }
            else {
                // A mission of a later year than the chosen one brings its year with it, so its pin is shown.
                if m.year != () && m.year > this.pin_year { this.year = m.year; this.pin_year = m.year; }
                this.chosen = key; this.tab = "card"; this.pins(); this.fly();
            }
        }
        "plan.back" => { this.tab = "missions"; }
        "plan.goto" => { this.go_to_place(); }
        "plan.view" => { this.open(key); }
        "plan.drive" => {
            let id = find_path(key);
            let name = "";
            for v in this.vehicles { if v[0] == key { name = v[1]; } }
            if name == "" || !known(id) { this.message = "This scene has no vehicle '" + key + "'."; }
            else {
                if this.driving != key { this.let_go(); }
                possess(id);
                this.driving = key; this.camera = "";
                this.message = "You drive the " + name + ": W and S forward and back, A and D turn, Space brakes, the right mouse button looks round. \"Fly freely\" lets go.";
            }
        }
        "plan.camera" => {
            if key == FLY {
                this.let_go();
                if this.camera != "" { this.stand_at(this.camera); } else { cmd("ObserveAvatar", #{}); }
                this.camera = "";
            }
            else if !this.cameras.contains(key) { this.message = "This scene has no camera '" + key + "'."; }
            else { cmd("SetActiveCamera", #{ name: key }); this.camera = key; }
        }
        "plan.base" => { this.open("sim/scenes/base_phase" + this.phase + ".usda"); }
        _ => { return; }
    }
    this.render();
}
