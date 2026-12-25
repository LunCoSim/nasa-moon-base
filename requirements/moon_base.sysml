package MoonBasePlan {
    private import ScalarValues::*;

    // What the twin shall show, and the test that checks each point. The limits
    // live with the data they belong to: data/terrain.json (tests), data/base.json
    // (rules, tests) and data/README.md (hardware sizes). Cases: twin.toml.

    constraint def NoFaults { in faults : Integer; faults == 0 }
    constraint def PinOnItsSite { in metres : Real; metres >= 0.0 and metres <= 30.0; }
    constraint def SizeAsPublished { in difference : Real; difference >= 0.0 and difference <= 0.05; }
    constraint def OnTheGround { in metres : Real; metres >= 0.0 and metres <= 0.5; }
    constraint def AtRest { in moved : Real; in tilt : Real; in speed : Real; moved <= 0.5 and tilt <= 4.0 and speed <= 0.05; }

    requirement def EveryFactSourced {
        doc /* MB-001. Every site, mission, phase and piece of hardware in data/ shall name at least one source listed in docs/REFERENCES.md, and every site shall lie on the Moon. Rationale: the twin is a reading of published plans; a fact without a source cannot be checked. Verification: analysis, tools/check_data.py, which tools/test.sh runs first; its self-test shows that a record without a source and a latitude of 95 degrees are refused. */
        require NoFaults;
    }
    requirement def TerrainIsLola {
        doc /* MB-002. The ground of the south pole map and of the Connecting Ridge shall have the heights of NASA's LOLA elevation maps at the check points of data/terrain.json, within the tolerances given there. Rationale: the maps are only worth pinning if the ground is the real ground. Verification: test, MoonBasePlan::TerrainRegionMatchesLola and MoonBasePlan::TerrainRidgeMatchesLola. */
        require NoFaults;
    }
    requirement def SitesPinned {
        doc /* MB-003. Every site of data/sites.json shall have a pin at its latitude and longitude, within 30 m, on the ground of each map that holds the place: the south pole map for places near the pole, the whole Moon for all. Rationale: the user asked for every location pinned. Verification: test, MoonBasePlan::PinsOnSouthPole and MoonBasePlan::PinsOnMoon. */
        require PinOnItsSite;
    }
    requirement def PinFaultsReported {
        doc /* MB-004. A pin moved off its site and a pin left out shall each be reported by name. Rationale: a check that cannot fail shows nothing. Verification: test, MoonBasePlan::PinFaultsFound, a scene with exactly these two faults. */
        require NoFaults;
    }
    requirement def WhoGoesWhereByYear {
        doc /* MB-005. Choosing a year in the panel shall list exactly the missions data/missions.json has for that year, and show a landing pin only when a mission to that site has flown or is planned by that year. Rationale: who goes where, and when, is the question the twin answers. Verification: test, MoonBasePlan::PanelFollowsYear. */
        require NoFaults;
    }
    requirement def UnknownSiteReported {
        doc /* MB-006. A mission whose site is in no data file shall be reported on the panel, stay in the list and get no pin. Rationale: a silent default would put a mission where nobody said it goes. Verification: test, MoonBasePlan::PanelReportsUnknownSite. */
        require NoFaults;
    }
    requirement def HardwareAtPublishedSize {
        doc /* MB-007. Every piece of hardware in data/hardware/ shall have a model in the gallery whose height, width and length are within 5 % of the data, standing on the ground at its own origin. Rationale: the models are for comparing sizes; sizes no source gives are named in each record. Verification: test, MoonBasePlan::HardwareSizes; MoonBasePlan::HardwareSizeFaultsFound shows that a missing model and a wrong model are reported. */
        require SizeAsPublished;
    }
    requirement def BaseGrowsByPhase {
        doc /* MB-008. The base scene of each phase shall hold exactly the items data/base.json lists for that phase, each of the right hardware, in its zone, at its place and within 0.5 m of the ground; a later phase shall keep what the earlier one had unless the data removes it. Rationale: the three scenes are the plan's three phases at one place. Verification: test, MoonBasePlan::BasePhase1Items, BasePhase2Items, BasePhase3Items; BaseFloatingItemFound and BaseMissingItemFound show that a floating and a missing item are reported. */
        require OnTheGround;
    }
    requirement def BaseLayoutFollowsItsRules {
        doc /* MB-009. Each phase's layout shall hold every delivery data/phases.json names for the site with its number, on ground no steeper than the rule for its kind, with landings and reactors at least 1000 m from where people live, cargo landers that stay at least 2000 m from the habitation, power and reactor zones, every remote region at least 2000 m from the pin with power of its own, no solar tower within reach of a lander's shadow, the reactor hidden from the habitats by ground, and no two items overlapping. Rationale: the positions are the study's choice and must at least obey the published rules (docs/BASE.md). Verification: analysis, tools/check_base.py, run by tools/test.sh; its self-test refuses 23 broken layouts. */
        require NoFaults;
    }
    requirement def EveryModelIsABody {
        doc /* MB-010. Every piece of hardware shall be a rigid body with the mass its record gives and collision shapes that stay inside what is drawn, reach its lowest point and keep it upright on a slope of 8 degrees; what is built into the ground shall be a fixed obstacle. Rationale: the user asked that all objects have proper physics; a mass no source gives is named as assumed. Verification: analysis, tools/check_data.py (each mass follows from the published numbers by its rule) and tools/check_physics.py, run by tools/test.sh; its self-test finds eight faults put in on purpose. */
        require NoFaults;
    }
    requirement def BodiesComeToRest {
        doc /* MB-011. Set down on its ground under the Moon's gravity, every body of the gallery and of the base shall be at rest after 12 s: within 0.5 m of its place, leaning no more than 4 degrees from how it was set down, slower than 0.05 m/s, and not below its ground. Rationale: a body with the wrong shapes or mass falls through, slides or tips; standing still is the proof that it has the right ones. Verification: test, MoonBasePlan::EveryModelSettles, BasePhase1Settles, BasePhase2Settles and BasePhase3Settles; BodyThatFallsThroughFound shows that a body without collision is reported. */
        require AtRest;
    }
    requirement def VehiclesDrive {
        doc /* MB-012. Each of the eight wheeled vehicles shall drive on LunCoSim's own wheel, suspension, motor and control components: at full throttle it shall cover between half and 1.2 times its top speed times the time, reverse, turn on the spot, stop when braked and never lean more than 10 degrees, on a flat floor and on the ground of the Connecting Ridge. Rationale: the user asked for proper physics and a twin that can be used; a rover that cannot be driven is a statue. Verification: test, MoonBasePlan::VehiclesDrive and VehiclesDriveOnTerrain, and PanelDrives for the panel's buttons; VehicleWithoutPowerFound shows that a vehicle whose motors get no power is reported. Not met and said so: a parked vehicle other than the excavator creeps, because LunCoSim's parking brake does not hold it (docs/PHYSICS.md, Parked). */
        require NoFaults;
    }
}
