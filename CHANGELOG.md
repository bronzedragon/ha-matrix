# Changelog

## 0.11.0-alpha.5
- Repair native calendar discovery/selection using explicit HA dropdown selectors with label/value IDs, a visible no-calendar error, and preferred single native Holiday calendar.
- Offer reviewed bulk auto-mapping of unambiguous exact standard holiday names from an explicitly chosen calendar. Preserve existing mappings, exclude observed-day variants, and leave unknown/ambiguous names for manual review.
- Permit explicitly selected enabled Home Assistant calendars (including Local calendar) for missing holiday events; do not scan unrelated calendars automatically. Only all-day events are eligible.
- Split broad calendar queries at local calendar-year boundaries, avoiding omission of intermediate years by the native Holiday provider. Deduplicate boundary events and fail closed on incomplete query results.
- Preserve Alpha 4 scheduling, showcase, astronomy, controls and entity IDs. Physical acceptance pending.

## 0.11.0-alpha.4
- Add opt-in All-Day Holiday Showcase for actual mapped civil holiday dates. Default Christmas cadence: deterministic random 15–30 minute start-to-start intervals, five-minute scene slots, no immediate repeats where alternatives exist.
- Add per-holiday Replace/Supplement and cadence controls, persisted master switch, native guide/status sensor and dashboard example. Respect authorization, manual override, enabled collections, protected programming, local midnight/DST and WLED restoration. Next skips a showcase without compressing the guide.
- Add collection priority controls and astronomical lookahead/lookback, cooldown, solar/lunar weight and no-notice weight options. Preserve existing effective airtime factors and defaults.
- Configuration import/export and reset remain outstanding; physical acceptance pending.

## 0.11.0-alpha.3
- Replace hardcoded civil holiday dates/algorithms and seasonal date ranges with explicit mappings to native Holiday calendars and a native Season sensor. No fallback provider or inferred date.
- Add native configuration for a selected Season sensor and each holiday collection’s exact event name, independent calendar, and lead-in/lead-out days. Support exact semicolon-delimited names from combined Holiday events. Existing collection enable switches remain authoritative.
- Preserve the Christmas/New Year weighting profile relative to mapped event dates, the duration-weighted engine, native Jewish Calendar candle nights and New Year’s Eve extension relative to the mapped New Year event.
- Refresh selected calendar caches on setup, on mapping changes, on manual refresh and with 5-minute retry checks/6-hour renewals; isolate failures.
- Add Schedule sources diagnostics and dashboard mapping-health example. Existing settings and artwork are retained; explicit mapping is required after upgrade.
- All-Day Holiday Showcase and further configurable policy remain Alpha 4 scope; physical acceptance pending.

## 0.11.0-alpha.2
- Add native per-controller Morning and Evening options forms, with independent enablement, fixed local times and sunrise/sunset offsets.
- Preserve legacy offsets on migration and rollback; retire the four superseded offset number entities for this integration only.
- Resolve overnight windows and DST safely, including missing solar events. Make the existing New Year’s Eve extension optional; never shorten an explicitly longer evening window.
- Apply changes without reloading the renderer or interrupting manual playback; replan active windows immediately. Add Operating windows diagnostics and dashboard example.
- Correct programming entity subscription to scheduling events instead of pixel updates.
- Preserve Alpha 1 holiday eligibility and weighted airtime policy; native Season/Holiday mapping is deferred to Alpha 3. Physical acceptance pending.

## 0.11.0-alpha.1
- Replace automatic whole-playlist selection with deterministic, duration-weighted animation programming; preserve manual playback, authorization, priority and protected Hybrid windows.
- Add Christmas/New Year transition defaults: New Year is ineligible before December 26 and after January 1. December 23 allocates 85:10:5 to Christmas, Winter and Zodiac.
- Add persisted per-collection airtime factors and read-only programming guide, effective weights and airtime sensors.
- Resume at the current clock-based slot; skip advances immediately; ordinary weight edits replan at the next slot boundary.
- Retain notification reservation, cooldown and restoration; notifications consume scheduled time. Calendar provider discovery exists but native calendar policy cutover remains a subsequent alpha.
- Add pure scheduler and simulated playback regression tests; physical Home Assistant/WLED acceptance pending.

## 0.10.6
- Restore original English native scrolling text definition from the immutable archive.
- Hebrew uses FastLED Cloud palette 7 and uniform glyph color shifting one palette index per scroll step, matching WLED 16.0.1 original gradient-off mode. Nominal step 150 ms; independent palette phase across ribbon loops.

## 0.10.5
- Both Hanukkah greetings use a shared shifting blue-white gradient.
- English uses pixel rendering for matching colors, retaining ID and leftward motion. Hebrew retains its existing bitmap and rightward motion.

## 0.10.4
- Replace hand-drawn Hebrew lettering with a shaped bitmap rasterized from the supplied Heebo variable font at weight 700 and 19 px.
- Retain RTL text, rightward movement, colors and playlist timing.

## 0.10.3
- Add Hebrew Hanukkah greeting, visual RTL text scrolling right via Matrix pixels.
- Retain English greeting and add a 120-second Hebrew slot.
- Preserve original archive; 90 displays.

## 0.10.2
- Add current Lunar Phase artwork using native Moon integration; eight representative phases and hemisphere orientation.
- Preserve existing lunar event notifications and schedules; 89 displays on compatible 20 × 20 panels.

## 0.10.1
- Add native Theme selector, filtering existing Display options by collection.
- Default Display and Playlist to None / Off, with safe Stop behavior when played.
- Keep existing unique IDs, catalog counts, scheduling and live preview.

## 0.10.0 — production pre-release candidate
- Retire duplicate WLED firmware and LED count sensors, with exact per-entry registry cleanup.
- Keep matrix geometry, scheduling, playback and astronomy diagnostics; retain direct pixel API and restoration.
- Add migration and inventory regression coverage and update installation/cutover documentation.
- Physical legacy cutover and release acceptance pending.

## 0.4.0
- Bundle 75 original production displays, 652 stored pixel frames and 437 PNG previews across 16 collections.
- Validate and load declarative JSON collections without executing YAML templates.
- Retain six diagnostic displays; 81 options for 20 × 20 targets.
- Preserve native text parameters, Dreidel randomized result and all eight Menorah night sequences.
- Add explicit Hanukkah night selection and extend manual duration to 900 seconds.
- Retain off-by-default renderer authorization and conservative brightness. Scheduling and dashboard preview remain deferred.

## 0.3.0
- Opt-in diagnostic renderer and six generated display definitions.
- Native controls, variable timing, bounded playback, stop and best-effort state restoration.
- Read-only discovery and existing configuration retained; no production playback library or scheduler yet.

## 0.2.0
- Read-only WLED mDNS discovery and native WLED entry selection.
- Detect native panel dimensions and existing rectangular 2D segments.
- Reconfigure host and selected geometry with MAC identity verification.
- Preserve existing configuration entries and diagnostic entity IDs.
- Expanded geometry unit tests. Rendering remains disabled.

## 0.1.1
- Bundled approved brand icons.

## 0.1.0
- Initial read-only integration scaffold.
