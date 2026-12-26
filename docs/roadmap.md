# Matrix Display development roadmap

Accepted baseline: v0.10.6 (commit `868bcc9f45af3c77660d1ef5a3bed52be79a8131`). All 13 physical acceptance tests and both GitHub workflows passed. Legacy migration and rollback acceptance remain separate production-release requirements.

## v0.11.0 — Weighted Programming Scheduler and configurable scheduling

### Alpha 1 — duration-weighted programming runtime
- Build deterministic per-window animation lineups with airtime quotas, absolute clock slots, independent ordered collection rotations and slot-boundary recalculation.
- Correct Christmas/New Year overlap using migration defaults; expose persisted native airtime factors and guide/airtime diagnostics.
- Preserve individual slot duration, notification reservation/cooldown, manual control and the accepted renderer.
- Physical acceptance: PASS (user-reported, 2026-12-25). Both GitHub Actions workflows passed on commit `90e612f345736aa79c0c5aaab99419d7cbe162b6`. The immutable `v0.11.0-alpha.1` prerelease is the accepted weighted-programming checkpoint. Native calendar selection, calendar mappings and window configuration remain separate stages.

### Alpha 2 — configurable operating windows
- Independent Start/Stop selectors: fixed time, sunrise, sunset, sunrise plus/minus duration, sunset plus/minus duration; independent window enablement and overnight operation.
- Migrate saved offsets, retain original storage for rollback, and retire the four superseded number controls; native options flow and operating-window sensor.
- Apply validated options live, preserving manual override and renderer authorization. Optional New Year’s Eve extension retains the Alpha 1 default.
- Physical acceptance pending.

### Alpha 3 — native Holiday and Season mapping
- Discover native Season sensor instances and select the authoritative astronomical or meteorological source. No hardcoded seasonal dates.
- Discover native Holiday calendar instances and map exact calendar event summaries to holiday playlists. No hardcoded civil holiday dates or fallback calculations. Jewish Calendar remains authoritative for Hanukkah nights.
- Expose holiday lead-in/lead-out windows through native options; existing per-collection enablement remains authoritative. Missing or unavailable providers make only dependent schedules ineligible.
- Native mappings implemented, with explicit post-upgrade configuration, independent provider caches, and health diagnostics. Physical acceptance pending.

### Alpha 4 — All-Day Holiday Showcase and policy controls
- Add optional per-holiday All-Day Holiday Showcase: deterministic randomized 15–30 minute cadence, five-minute scene duration, replace or supplement normal windows, actual mapped holiday dates only, and idle periods. Preserve protection, authorization and manual override.
- Make playlist and holiday weights, astronomical event weights, lookahead, notification cooldown and protected holiday priority configurable.
- Store validated settings per controller; persist through restart and upgrade. Existing behavior remains the default.
- Physical acceptance pending. Configuration import/export and reset to defaults remain outstanding for the next v0.11.0 policy milestone.
- Preserve renderer authorization, automatic scheduling preferences, manual override behavior, notification safeguards and existing entity IDs.

### Alpha 5 — Holiday mapping acceptance fixes
- Correct year-spanning event reads and native dropdown selection.
- Review unambiguous bulk mappings from one explicitly selected calendar; allow manual selection of other registered calendars.
- Preserve all existing mappings and Alpha 4 settings. Physical acceptance pending; import/export and reset remain outstanding.

## v0.11.1 — Interactive programming guide

- Visual chronological guide, current/next slots, planned and observed airtime, eligible collections and effective weights.
- Native entities and a basic dashboard example ship in alpha 1; a dedicated visual card and interaction are deferred.

## v0.12.0 — Decouple images and animations into installable sub-packages

- Define versioned declarative collections with compatibility and integrity validation.
- Support independent download, installation, update and removal, including community and local collections.
- Dynamically register themes, displays, playlists and optional schedule defaults without overriding user scheduling policy.
- Migrate all 84 non-diagnostic displays while retaining stable display IDs; keep six diagnostics in core.
- Share installed artwork storage in preparation for multiple controllers.

## v0.13.0 — Dynamic brightness overrides

- Configurable default playback brightness, time and sunrise/sunset adjustments, ambient light sensor support, and per-theme/display/playlist overrides.
- Manual brightness adjustment and safe restoration of original WLED brightness.

## v1.0.0-rc1 — Multiple matrix controllers

- Independent controller configuration, identity, scheduling, weights, brightness, playback and live previews.
- Shared artwork storage, independent notification histories and controller failure isolation.

## v1.0.0 — Production release

- Complete regression, package management, and multiple-controller acceptance testing.
- Verify legacy migration and rollback, final HACS/Hassfest validation, user and developer documentation, and stable GitHub release.

Milestones are planned scope, not claims of completed implementation. This roadmap supersedes prior milestone numbering; v0.10.6 remains the prior rollback baseline; v0.11.0-alpha.1 is the accepted development prerelease, not a production release.
