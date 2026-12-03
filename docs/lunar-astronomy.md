# Lunar Astronomy v0.1.0 — provider contract

Companion repository: `bronzedragon/ha-lunar-astronomy` (to be created). Follow Solar Astronomy v0.2.3: Skyfield 1.54, UI config flow, local_polling service, HACS/hassfest, bundled branding. Native Moon remains authoritative for ordinary phases.

## Entities
Seven UTC timestamp sensors under `sensor.lunar_astronomy_`: `next_named_moon`, `next_blue_moon`, `next_supermoon`, `next_harvest_moon`, `next_hunters_moon`, `next_lunar_eclipse`, `next_total_lunar_eclipse`. One `calendar.lunar_astronomy`. Blood Moon is an alias of total eclipse, not an eighth sensor. No standalone phase, rise/set, distance or illumination sensors.

## Calculation
Use HA latitude, longitude, elevation and timezone. Full moons classified by local month; traditional North American names available for every full moon, independent of Matrix filters. Wolf, Snow, Worm, Pink, Flower, Strawberry, Buck, Sturgeon, Corn, Hunter's, Beaver, Cold; Harvest closest to local autumn equinox, Hunter's following Harvest, preserve month aliases. Blue = second full moon in local month. Super = geocentric full-moon distance <=360000 km (proposed convention). Multiple tags per event, stable UTC event ID. Partial/total umbral eclipses only; Moon center must reach at least twice apparent lunar diameter above horizon during relevant phase. Total sensor requires qualifying visibility during totality itself. Total eclipse with partial phases only locally visible qualifies only for general eclipse sensor. Store actual contacts, maximum, local visible intervals, totality visibility/duration, altitude threshold. Search multiple years bounded by ephemeris coverage; cache, compute outside HA event loop, handle missing results and ephemeris errors. No normal runtime network requirement after provisioning.

## Matrix
Provider always exposes all events. Matrix enables/disables named moons as collection and individually, plus Blue, Super, Harvest, Hunter's, partial eclipse and total eclipse independently. 14-day advance notice, proposed 3-day post-event window, existing morning/evening scheduling, manual override and renderer authorization. Calendar history supports post-event notices. Deduplicate event/display IDs; distinct classifications can rotate. Blue disk, enlarged supermoon, amber rising Harvest, shadow progression for eclipse, copper-red only when totality locally visible. Match existing production animation IDs/assets before adding anything; no provider WLED writes. Missing provider skips notices.

## Implementation sequence
1. Dedicated repo and scaffold; inspect/reuse Solar ephemeris provisioning and coordinator conventions.
2. Pure full-moon classification and eclipse engine; independent reference fixtures for contacts and local visibility.
3. Seven sensors, calendar, config flow, coordinator and stable IDs; restart and config changes.
4. HACS metadata, hassfest/HACS/unit workflows, branding, release.
5. Matrix adapter and animation mapping; per-event controls and scheduler acceptance.

## Acceptance
Seven future timestamps when available; calendar unique records; local month/year/DST and hemisphere correctness; overlapping tags; partial-only visibility of global total eclipse; locally visible totality and below-horizon rejection; two-diameter threshold; multi-year search; no blocked HA loop; restart stability; native Moon/Solar unaffected; Matrix manual override, authorization, disabled collections/events, 14-day boundaries; HACS/hassfest pass. Informational display, not observational-grade.
