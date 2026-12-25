# What is fact and what is assumed

The twin shows a plan, not a place that exists. This page says which parts come
from published sources, which are the study's own choices, where sources
disagree and what is left out. Sources are named by their key in
[REFERENCES.md](REFERENCES.md). Facts were read on 25 December 2026; the plan
changes every few months.

## What the sources say, in short

- NASA announced the Moon Base on 24 March 2026 (`nasa-ignition`). It is built
  in three phases near the lunar south pole: robotic landings and first crews
  (now to 2029), first infrastructure (2029 to 2032), people living there (2032
  on) (`nasa-moonbase-phases`).
- **The latest and fullest statement is NASA's Moon Base volume of 17 December
  2026** (`nasa-vol02-moon-base`, 109 pages, read in full). It names the phases
  Access and Awareness, Enabling Infrastructure, and Living and Working; gives
  each phase goals with success criteria and a table of performance figures;
  draws the distances to keep between landers, habitats and the reactor; and
  shows the base as a central habitation region with remote exploration
  regions kilometres away. The twin's facts from it name their page
  (`pages` in `data/`, and the tables of [PLAN.md](PLAN.md)).
- Through Phase 3 NASA counts 81 launches, 73 landings and about 214 t brought
  to the surface (`nasa-ignition-slides`, `nasa-users-guide`).
- **No lunar landing happened in 2026.** Every robotic landing planned for the
  year slipped to 2027, and the first three Moon Base missions with it
  (`wiki-clps`, `nasa-event-blue-moon-mk1`). Artemis II flew round the Moon in
  April 2026 (`wiki-artemis-program`).
- **NASA has not chosen a site for the base** and publishes no coordinates. It
  studies several areas and says the base will not occupy a single site
  (`nasa-moonbase-faq`). The December volume calls its own site layouts
  "purely notional" and leaves site selection to later work
  (`nasa-vol02-moon-base`, page 13).
- **No crewed landing has a site.** Artemis IV (early 2028) and V (late 2028)
  go to the south pole; the nine candidate regions date from October 2024 and
  an earlier plan (`nasa-landing-regions-2024`, `lpsc-2026-1901`). Artemis VI
  and later have no dates, crews or sites: NASA has stated only the pace.

## The study's own choices

| Choice | Why | Where |
|---|---|---|
| The base is drawn on the Shackleton Connecting Ridge, at 89.421° S, 149.472° W | NASA names the ridge as the landing place of its first Moon Base mission and names no other place for the base. The point is a candidate site of a 2026 paper (`jgr-connecting-ridge`), not a NASA site | `data/sites.json`, `shackleton-connecting-ridge` |
| The pin of Moon Base I is the base pin | NASA gives no target for the lander, only "within 100 m" of it | `data/missions.json`, `moon-base-1` |
| Each of the nine candidate regions is one point | NASA publishes outlines on a map, not coordinates. The points were read off that map by a third party to about 0.5 km (`lunar-lookout`) | `data/sites.json`, kind `candidate` |
| A mission aimed at a mountain or crater is pinned at the feature's catalogue centre | No target is published. The site's `position` says `feature` | `data/sites.json` |
| A mission with no published place has no pin | It is listed with its region in words ("Lunar south pole; no site published") | `data/missions.json`, `site` null |
| A mission's `year` is the first year of its `date`, and the date is the one its main source gives | Dates slip and sources differ; the note of a mission gives the other dates (Chang'e-8: 2029, some say 2028; Chandrayaan-4: 2028, one list says 2027 to 2028) | `data/missions.json` |
| The layout of the base: a central region of five zones (habitation at the pin, scouting, power, landing zone, reactor), a cargo field, four remote regions, every position, and the number of each item where NASA gives none | NASA has published what each phase delivers, distances to keep and notional layouts, not a site plan. The distances follow NASA's placement figure (`nasa-vol02-moon-base`, page 12): the reactor 1 km from people, landings more than 1 km and parked cargo landers more than 2 km from permanent infrastructure, remote regions 2 km or more away. The rules, their sources and what is assumed are in [BASE.md](BASE.md) | `data/base.json`, each item's `assumed` |
| Where the four remote regions are (3.5 to 9.8 km from the pin) and what stands in each | NASA's layouts show two remote regions in Phase 2 and four in early Phase 3, each with its own power, on a "representational site". The twin puts them on the most level, best-lit ground of the detailed terrain; one is 0.5 km from where the LUPEX rover of Japan and India is expected, which a real plan would have to settle with them | `data/base.json`, zones with `remote` |
| One cargo lander model (Blue Moon Mark 1) stands for every cargo lander of 2 to 5 t in Phases 2 and 3; the two heavy cargo landers of the cargo field use the crew landers' models (Starship, Blue Moon Mark 2) | NASA asks for landers of 2 to 5 t from at least three companies and names none | `data/phases.json`, `delivers` |
| Hardware shapes | Built from published sizes and pictures. Only four surface pieces (CLV-1, the pressurised rover, MoonFall, VIPER) have all three sizes from a source; for the rest at least one size is read off pictures. The scale of Lanyue, the Chang'e-7 lander and Nova-D is a guess: no size is published. PROMISE uses the size of the Curiosity rover; the US habitat, the landing pad, the cargo container and the utility vehicle have no chosen design and are generic. What is assumed is named per piece in the hardware table of [PLAN.md](PLAN.md) | `data/hardware/*.json`, field `assumed` |
| The date of the maps (24 October 2027) and of the base scenes (1 November 2027) | NASA gives no landing day. Both are moments of polar summer when the Sun, 1.5 degrees above the horizon, lights the places shown | `data/terrain.json`, `data/base.json`, `epoch` |
| How the scenes look: exposure, a faint light in the shadows, the size and colour of pins, the rings round craters, camera places | Choices for a readable picture. The real Moon has no fill light and its craters are not round | `data/terrain.json`; [TERRAIN.md](TERRAIN.md) |
| The mass of 16 of the 29 models that are bodies: five landers at 40 % of their fuelled mass (Blue Moon Mark 1, Blue Ghost, Lanyue, the Chang'e-7 lander, Argonaut); Griffin at its published mass, which may include propellant; and ten with no published mass (Nova-D 2,000 kg, the astronaut in a suit 200 kg, the Pegasus terrain vehicle 950 kg, the US habitat 12,000 kg, the reactor 6,000 kg, the solar station 1,500 kg, the radio tower 500 kg, PROMISE 500 kg, the RTG station 150 kg, the utility vehicle 1,000 kg) | A body needs a mass. Each record says why it has the one it has | `data/hardware/*.json`, `physics`; [PHYSICS.md](PHYSICS.md) |
| How mass is spread in a model (evenly through its collision shapes), friction (0.7 static, 0.6 sliding), bounce (0.05), and that an item may stand only on ground half as steep as the slope it would tip on | No source gives them. The astronaut's centre of mass is set by hand | `data/physics.json`; [PHYSICS.md](PHYSICS.md) |
| How the eight wheeled models drive: the top speed of four (VIPER and PROMISE 0.72 km/h, FLIP 3.6 km/h, the utility vehicle 5 km/h), and for all eight the mass of a wheel, its spring, damper, tyre, brake, motor and gear, sized from mass, wheel radius and top speed in the proportions of LunCoSim's own rover; all steer like a tank | No maker publishes them. The other four top speeds are published | `data/physics.json`, `vehicles`; `physics.drive` in `data/hardware/surface.json`; [PHYSICS.md](PHYSICS.md) |
| The Drive view: the eight wheeled vehicles in a row 220 m west of the habitats | A place to drive them, not part of any plan. Found by search: ground that slopes less than 2.7 degrees and faces the Sun | `data/base.json`, `drive_yard`; [PHYSICS.md](PHYSICS.md) |
| Pins on the whole Moon stand on a smooth sphere | The globe has no relief; a site can be a few kilometres higher or lower | `sim/scenes/moon.usda` |

## Where sources disagree

| Question | One source | Another | The twin uses |
|---|---|---|---|
| Launches in the plan | 81 (`nasa-ignition-slides`, `nasa-users-guide`) | 79 (`techtimes-moon-base`, an adding mistake) | 81 |
| Cost | About $20 billion over 7 years, said by the Administrator (`cbs-moon-base`, `spaceflightnow-moon-base`) | $30 billion over 11 years (`techtimes-moon-base`, `astronomy-moon-base`) | Both are shown; NASA has published no total |
| Phase dates | Now to 2029, 2029 to 2032, 2032 on (`nasa-moonbase-phases`, `nasa-moonbase-factsheet`) | Now through 2028, 2029 to 2033, 2033 to 2036 (`nasa-ignition-slides`) | The web pages' dates, with 2036 as the last year shown |
| Phase names | Access and Awareness; Enabling Infrastructure; Living and Working (`nasa-vol02-moon-base`, pages 17 to 19) | Three older sets: the web pages, the fact sheet, the March release | The December volume's names; the others are in `data/phases.json` |
| When Lunar Reactor 1 arrives | Phase 2: drawn in the central region of the volume's Phase 2 layout, a figure dated May 2026 (`nasa-vol02-moon-base`, page 18); "ready for launch by 2030" on the March slides (`nasa-ignition-slides`) | Phase 3: "Phase 3 also introduces initial nuclear surface power ... Nuclear systems will launch when ready" (the same volume, page 49); its element page ticks Phase Three+ only (page 86); NASA's spreadsheet allocates it functions from Phase 3 (`nasa-lunar-decomposition-2026`) | Delivered in Phase 2, as NASA draws it, and standing in Phase 3. Read it as: the reactor may land in Phase 2; NASA counts on its power from Phase 3. Three of the four statements in the December release point to Phase 3, so the reactor in the Phase 2 scene is the least certain item of the base |
| Logistics of Phase 2 | 2-ton open pallets; pressurised carriers that mate with a habitat come in Phase 3 (`nasa-vol02-moon-base`, pages 58 to 63) | First deliveries of 0.5 to 1.5 t (`nasa-ignition-slides`) | The volume: two pallets in Phase 2, pressurised containers in Phase 3 |
| The cargo rover | "Lunar Utility Rover", Phases 2 and 3, maker not named (`nasa-vol02-moon-base`, page 83) | Canada's Lunar Utility Vehicle, 2030s (`csa-utility-rover`) | Canada's, in Phase 3; the hardware record notes the difference |
| How far landers stay from the base | More than 1 to 2 km; cargo landers more than 2 km (`nasa-vol02-moon-base`, page 12) | 1 km and more in earlier studies (`nasa-mobility-drivers-2024`) | Landings 1 km or more away; cargo landers that stay, more than 2 km |
| Site of the base | "Primary site" on the Connecting Ridge (`astronomy-moon-base`); "rim of Shackleton" (`techtimes-moon-base`) | NASA: no site chosen (`nasa-moonbase-faq`) | NASA's statement; the pin is marked as the study's choice |
| Griffin Mission One's site | Nobile crater (`nasa-event-griffin`) | Mons Mouton (`nasa-moonbase-phases`); the Nobile region near Mons Mouton (`wiki-griffin-1`) | Pinned at Mons Mouton, with the disagreement in its note |
| Artemis III date | 2027 (`nasa-artemis-iii`) | Mid-2027 (`wiki-artemis-iii`); late 2027 in press | 2027 |
| IM-4 | 2027 (`wiki-im-4`) | 2028 (`planetary-clps`) | 2027, noted |
| Terrain vehicles on the Moon | 2028 (`nasa-moonbase-phases`) | Before the first crew in early 2028 (`spaceflightnow-ltv`) | 2028 |
| Luna-28 | 2034 (`wiki-luna-27`) | 2036 (`meduza-luna`) | 2034, noted |
| MoonFall drones | Four (`nasa-update-rovers-landers`) | "Three" in one place of `jpl-moonfall` | Four |
| The phases of PROMISE | Phase 1 (`nasa-vol02-moon-base`, page 84) | Listed from Phase 1, but its three functions are allocated in Phase 2 only (`nasa-lunar-decomposition-2026`) | Phase 1, as the volume and the mission's date say |
| The phases of VIPER and MoonFall | Phase 1 only (`nasa-vol02-moon-base`, pages 92 and 93) | Functions in every phase (`nasa-lunar-decomposition-2026`) | Delivered in Phase 1 and still at the base later, which fits both |
| How often crews land | Twice a year in Phase 2 (`nasa-moonbase-phases`) | "A minimum of annual crewed landings or more frequently" as the aim of Artemis (`nasa-vol01-artemis`, page 6) | Twice a year in Phase 2; the Artemis volume gives the floor |

## What is left out

- Orbiters and relay satellites, except where they share a landing mission.
- Launch vehicles and the journey: the twin starts on the surface.
- Most of the plan's 73 landings: the base scenes show nine landers (the first cargo lander, a crew lander of each provider, one cargo lander in each of the four remote regions, and in Phase 3 two heavy cargo landers in the cargo field). Landers and rovers that go to another place are on the map, not at the base.
- Elements of NASA's volume that are not on the surface: the relay satellite networks, CAPSTONE 02 and the orbital transfer vehicles (`nasa-vol02-moon-base`, pages 76, 90, 91).
- Science and technology payloads of the remote regions: the lander that carries them is drawn, the payloads are not.
- Motion and power. Every model is a body that stands on the ground under the
  Moon's gravity ([PHYSICS.md](PHYSICS.md)), but nothing flies, lands or
  generates power, and no part of a model moves against another.
- Interiors, cables, regolith berms as built, dust.
- Ground detail below the maps' spacing (200 m on the south pole map, 20 m on the ridge): rocks, small craters, a colour map.
- Anything after 2036.

## Not checked

- Of NASA's December 2026 architecture these were read in full: the 11-page
  update (`nasa-architecture-update-2026`), the Artemis volume
  (`nasa-vol01-artemis`, 20 pages) and the Moon Base volume
  (`nasa-vol02-moon-base`, 109 pages), from the text of the PDF files. Of the
  Foundations volume (`nasa-vol00-foundations`, 65 pages) section 3.1 was read
  and the rest searched for the Moon Base, its phases and dates. The Mars
  volume and the Mars spreadsheet were not read.
- Of the spreadsheets, the element sheets of the Lunar Decomposition
  (`nasa-lunar-decomposition-2026`) were read by program and three rows of the
  Data Gaps (`nasa-data-gaps-2026`) by eye. Its sheets of functions and use
  cases, and the 57 technology gaps, were opened and nothing was taken from
  them.
- The phase each element is ticked for in the volume was taken from where the
  tick stands on the page. Each was then compared with the spreadsheet's
  element sheets: they agree for nine elements and differ for three (MoonFall,
  VIPER, PROMISE), as `docs/PLAN.md` and the table above say.
- NASA's spreadsheet has a column "Prospecting Rovers" (work on local resources
  from Phase 2) that the volume does not describe. The twin's IPEx excavator
  does that kind of work; NASA does not say they are the same, so the twin does
  not link them.
- Sources other than NASA's December documents and its user's guide were read
  through a summarising tool, so fine wording may differ from the page. Each
  number in `data/` was copied as the tool quoted it.
- On 25 December 2026 all 189 source addresses were asked for by program. 180
  answered. Nine did not, and none of them is known to be gone: five refuse
  programs (`spaceflightnow-moon-base`, `spaceflightnow-ltv`,
  `spaceflightnow-griffin-1-2026`, `phys-esa-seats`, `jgr-connecting-ridge`),
  one sends a program in circles (`intuitive-machines-nova-d`), the two of the
  USGS gazetteer (`usgs-gazetteer`, `usgs-mons-malapert`) had a security
  certificate that expired that day, and one answered "unavailable"
  (`natureasia-rimae-bode`; the Internet Archive holds a copy of 19 August
  2026).
