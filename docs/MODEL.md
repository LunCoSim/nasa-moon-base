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
- Through Phase 3 NASA counts 81 launches, 73 landings and about 214 t brought
  to the surface (`nasa-ignition-slides`, `nasa-users-guide`).
- **No lunar landing happened in 2026.** Every robotic landing planned for the
  year slipped to 2027, and the first three Moon Base missions with it
  (`wiki-clps`, `nasa-event-blue-moon-mk1`). Artemis II flew round the Moon in
  April 2026 (`wiki-artemis-program`).
- **NASA has not chosen a site for the base** and publishes no coordinates. It
  studies several areas and says the base will not occupy a single site
  (`nasa-moonbase-faq`).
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
| A mission's `year` is the earliest year its sources give | Dates slip; the note of each mission gives the range | `data/missions.json` |
| The layout of the base: five zones (habitation at the pin, scouting, power, landing zone, reactor), every position, and the number of each item where NASA gives none | NASA has published lists of what each phase delivers, not a site plan. The distances between zones follow published rules (landings and the reactor at least 1 km from where people live); the rules, their sources and the 17 assumptions are in [BASE.md](BASE.md) | `data/base.json`, each item's `assumed` |
| Hardware shapes | Built from published sizes and pictures. Only four surface pieces (CLV-1, the pressurised rover, MoonFall, VIPER) have all three sizes from a source; for the rest at least one size is read off pictures. The scale of Lanyue, the Chang'e-7 lander and Nova-D is a guess: no size is published. PROMISE uses the size of the Curiosity rover; the US habitat, the landing pad, the cargo container and the utility vehicle have no chosen design and are generic. What is assumed is named per piece in the hardware table of [PLAN.md](PLAN.md) | `data/hardware/*.json`, field `assumed` |
| The date of the maps (24 October 2027) and of the base scenes (1 November 2027) | NASA gives no landing day. Both are moments of polar summer when the Sun, 1.5 degrees above the horizon, lights the places shown | `data/terrain.json`, `data/base.json`, `epoch` |
| How the scenes look: exposure, a faint light in the shadows, the size and colour of pins, the rings round craters, camera places | Choices for a readable picture. The real Moon has no fill light and its craters are not round | `data/terrain.json`; [TERRAIN.md](TERRAIN.md) |
| Pins on the whole Moon stand on a smooth sphere | The globe has no relief; a site can be a few kilometres higher or lower | `sim/scenes/moon.usda` |

## Where sources disagree

| Question | One source | Another | The twin uses |
|---|---|---|---|
| Launches in the plan | 81 (`nasa-ignition-slides`, `nasa-users-guide`) | 79 (`techtimes-moon-base`, an adding mistake) | 81 |
| Cost | About $20 billion over 7 years, said by the Administrator (`cbs-moon-base`, `spaceflightnow-moon-base`) | $30 billion over 11 years (`techtimes-moon-base`, `astronomy-moon-base`) | Both are shown; NASA has published no total |
| Phase dates | Now to 2029, 2029 to 2032, 2032 on (`nasa-moonbase-phases`, `nasa-moonbase-factsheet`) | Now through 2028, 2029 to 2033, 2033 to 2036 (`nasa-ignition-slides`) | The web pages' dates, with 2036 as the last year shown |
| Phase names | Three sets: the web pages, the fact sheet, the March release | | The web pages' names; the others are in `data/phases.json` |
| Site of the base | "Primary site" on the Connecting Ridge (`astronomy-moon-base`); "rim of Shackleton" (`techtimes-moon-base`) | NASA: no site chosen (`nasa-moonbase-faq`) | NASA's statement; the pin is marked as the study's choice |
| Griffin Mission One's site | Nobile crater (`nasa-event-griffin`) | Mons Mouton (`nasa-moonbase-phases`); the Nobile region near Mons Mouton (`wiki-griffin-1`) | Pinned at Mons Mouton, with the disagreement in its note |
| Artemis III date | 2027 (`nasa-artemis-iii`) | Mid-2027 (`wiki-artemis-iii`); late 2027 in press | 2027 |
| IM-4 | 2027 (`wiki-im-4`) | 2028 (`planetary-clps`) | 2027, noted |
| Terrain vehicles on the Moon | 2028 (`nasa-moonbase-phases`) | Before the first crew in early 2028 (`spaceflightnow-ltv`) | 2028 |
| Luna-28 | 2034 (`wiki-luna-27`) | 2036 (`meduza-luna`) | 2034, noted |
| MoonFall drones | Four (`nasa-update-rovers-landers`) | "Three" in one place of `jpl-moonfall` | Four |

## What is left out

- Orbiters and relay satellites, except where they share a landing mission.
- Launch vehicles and the journey: the twin starts on the surface.
- Most of the plan's 73 landings: the base scenes show five landers (the first cargo lander, a crew lander of each provider, and in Phase 3 two cargo landers on pads). Landers and rovers that go to another place are on the map, not at the base.
- Physics. Nothing drives, flies or generates power; the models stand where the
  plan puts them. LunCoSim can do those things and a later version may.
- Interiors, cables, regolith berms as built, dust.
- Ground detail below the maps' spacing (200 m on the south pole map, 20 m on the ridge): rocks, small craters, a colour map.
- Anything after 2036.

## Not checked

- NASA's December 2026 architecture volumes (`nasa-architecture-definition`, of which only the 11-page update `nasa-architecture-update-2026` was read)
  were not read in full; they may give detail for 2029 and later that the web
  pages lack.
- Several pages were read through a summarising tool, so fine wording may
  differ from the page.
