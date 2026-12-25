# Weighted programming scheduler — v0.11.0-alpha.3

The scheduler builds a complete, deterministic, chronological lineup of individual animations for each active morning or evening window. It preserves the existing production library, native WLED renderer, manual playlist controls, and astronomy provider/notification controls. The accepted v0.10.6 renderer remains unchanged.

## Scheduling modes

- **Hybrid:** eligible collections share airtime, except a protected holiday window, during which the highest protected priority plays exclusively. Hanukkah evenings begin no earlier than sunset; the New Year's Eve evening can extend to 01:00 on January 1 (enabled by default).
- **Weighted:** all eligible collections in the active window share airtime. Protected-window astronomy interruptions remain suppressed; selecting Weighted intentionally permits mixing during those holiday windows.
- **Priority:** only the highest-priority eligible collection plays. This mode ignores airtime factors and holiday lead-in expansion.

Automatic scheduling and renderer authorization remain independent and persisted. Stop or manual playback holds automatic control until Resume or explicitly enabling automatic scheduling. Disable legacy writers before authorizing the renderer. When authorization or automatic scheduling is off, the lineup remains visible but does not write WLED. Missing display/provider collections are excluded and reported in schedule candidate attributes.

## Weight and time allocation

A collection's base holiday/season weight is multiplied by its native **airtime factor** percentage (default 100, range 1–1000). For example, Winter's weight 10 at a factor of 200 becomes 20. Factors persist per controller; use the existing collection enable switches to disable eligibility, and set factors back to 100 to restore defaults. Priority mode ignores the factors. Solar remains notification-only and has no airtime factor.

A weighted virtual midpoint scheduler chooses the next complete animation from each ordered collection rotation by elapsed seconds, not slot count. Short animations do not gain airtime merely because there are more of them. The final slot may be clipped to fit the window, and physical WLED setup/restoration can shorten the displayed portion by seconds. Equal inputs produce an identical guide on restart; elapsed slots are skipped and the current animation restarts for its remaining time (not at an exact pixel-frame position).

Alpha 3 uses independently configured fixed or solar endpoints and exact native Season/Holiday provider mappings. See [native calendar configuration](schedule-configuration.md#stage-5--native-calendar-mappings-v0110-alpha3). The example profile below assumes actual Christmas Day and New Year’s Day mappings, default lead periods, and a winter Season sensor. The dates are illustrations of the relative policy, not hardcoded eligibility.

| Date | Christmas | New Year | Winter | Zodiac |
| --- | ---: | ---: | ---: | ---: |
| Dec 20–23 | 85 | 0 | 10 | 5 |
| Dec 24–25 | 95 | 0 | 5 | 0 |
| Dec 26 | 75 | 15 | 5 | 5 |
| Dec 27 | 65 | 25 | 5 | 5 |
| Dec 28 | 50 | 40 | 5 | 5 |
| Dec 29 | 35 | 55 | 5 | 5 |
| Dec 30 | 20 | 70 | 5 | 5 |
| Dec 31–Jan 1 | 5 | 90 | 5 | 0 |
| Jan 2–6 | 75 | 0 | 20 | 5 |
| After Christmas lead-out, while native season is winter | 0 | 0 | 17 | 3 |

These are relative weights, not guaranteed percentages when other eligible holidays or user factors are present. With these mappings and default lead days, New Year is ineligible before December 26 or after January 1; explicitly changing the lead days or selected event changes eligibility. On December 31 the protected Hybrid evening is 100% New Year (relative to the chosen event); on a protected Hanukkah evening, Hanukkah takes precedence. With all default December 23 collections available, a four-hour window plans 203 minutes Christmas, 25 minutes Winter, and 12 minutes Zodiac.

## Operation and diagnostics

- Ordinary weight changes take effect at the next completed animation boundary; removed collections, protected priority changes, and window changes take effect immediately.
- Next immediately advances to the next scheduled animation, shifts the unused time forward into the end of the guide, and keeps the same window end. Skips and edited in-progress guides are transient; restarting reconstructs the deterministic base lineup from the saved settings.
- Solar/lunar notifications reserve existing persisted history and are inserted at animation boundaries outside protected windows. They consume wall-clock time; after notification playback the scheduler resumes the slot for the current time. No exact remaining-time quota is promised after an interruption.
- Observed airtime counts approximate elapsed renderer time in the current window since integration startup; it is not a measurement of physical LED emission and is not persisted. Planned allocations include slot durations independently of rendering and notification interruptions.
- Existing entity unique IDs are retained. Active playlist reports the current animation's collection; Schedule candidate reports the mixed mode or exclusive collection; Playlist position represents the guide slot index during automatic playback.

New native entities (names are generated per device; inspect your registry for IDs):

| Entity name | Meaning |
| --- | --- |
| Programming schedule | Slot count; `programs` attribute with collection, display, start, end and seconds |
| Current program / Next program | Actual active scheduled animation / next planned animation |
| Program start / Program end | Planned slot timestamp |
| Programming weights | Effective weights and persisted factors |
| Airtime allocation | Planned minutes; `allocations` attribute with planned seconds/percent and observed seconds |
| Christmas airtime factor (etc.) | Per-collection multiplier in percent |
| Operating windows | Saved references, resolved base windows, effective active programming window |
| Schedule sources | Explicit native provider mappings and health; source errors and current/next events |

The guide attributes are excluded from Recorder and programming entities refresh on programming events rather than each pixel frame. A basic native programming guide is included in [the dashboard example](../dashboards/matrix-display.yaml). A dedicated visual guide is planned for v0.11.1.

## Physical acceptance (Alpha 1 checkpoint; passed December 25, 2026)

Alpha 2 adds separate [operating-window acceptance checks](schedule-configuration.md#physical-acceptance).

1. Use the existing v0.10.6 release as rollback; back up Home Assistant configuration. Stop other WLED writers.
2. Select Hybrid and enable the relevant collections, renderer, and automatic scheduling. Set airtime factors to 100.
3. Verify Christmas/Winter/Zodiac are in the December 23 candidate pool, with no New Year; inspect Programming schedule for several distinct collections across the block.
4. Confirm current/next program, actual WLED animation, current slot timestamps, and preview match. Check that changing a weight updates future programming at a boundary.
5. Test Next, Stop, manual play, Resume, and restart with unchanged settings; restart should resume the current clock slot. Confirm a disabled collection is removed immediately.
6. Ensure solar/lunar notices do not interrupt protected windows; verify normal boundary insertion, notification history, and safe WLED restoration on stop.
7. Check Safari dashboard display, no unexpected frontend errors, no new HA repair warnings, and no unexpected device writes when authorization is disabled.
