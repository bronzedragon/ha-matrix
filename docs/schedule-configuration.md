# Configurable scheduling — v0.11.0

Implementation stage 1 established a pure configuration model and validation. Stages below describe the runtime cutover. Native calendar mappings are planned for a subsequent alpha.

Each controller stores two operating windows (morning/evening), each with independent start/stop endpoint objects. Endpoint modes are fixed, sunrise, sunset; relative modes carry a signed minute displacement local to that endpoint. Equal endpoints are invalid. Stop before start resolves against the following local date, including recalculating solar anchors for that date. Missing solar anchors invalidate the affected window only.

Planned calendar policy: Season eligibility comes from the selected native Season sensor, discovered by entity registry integration platform. Holiday eligibility comes from explicitly selected Home Assistant calendar entities and exact event summaries; all-day event end dates are exclusive. No internal holiday algorithms or fallback dates. Jewish Calendar remains the source for Hanukkah and its nightly artwork. Missing or ambiguous provider selection is never silently substituted.

Configuration defaults migrate prior offsets and weights without fixing dates. Calendar mappings and season source require explicit selection. Configuration values must be validated before persistence. User settings must not bypass renderer authorization, protected playback policy, manual override or restoration.

Subsequent stages: provider discovery and calendar cache; configuration UI and persistent runtime wiring; configurable notification policy; migration of retired global offset entities; regression and physical acceptance.

## Stage 2 — native provider adapters

`calendar_sources.py` discovers enabled native Season sensors and Holiday calendars by registry platform, including temporarily unavailable sources in selection choices. Explicit selected entities never fall back to another instance. Holiday events are normalized to exact summaries and exclusive all-day dates, deduplicated, cached independently per entity, and invalidated on query failure, unavailability, removal or seven-hour expiry. Query coverage is 368 days before and 369 days after the current local midnight, supporting configured lead windows up to 366 days. Queries are bounded to 60 seconds per calendar. An empty successful calendar differs from unavailable data. The adapter exposes event summary choices and read-only records for the next UI stage. Existing Providers owns the adapter and closes it on unload; refresh is deliberately not scheduled until runtime/configuration wiring is added. No provider count or accepted runtime behavior changes in this stage.


## Stage 3 — weighted programming runtime (v0.11.0-alpha.1)

The automatic scheduler now allocates elapsed airtime to individual animations and exposes persisted per-collection airtime factors. The existing date eligibility and solar-offset controls remain the migration defaults while the calendar mappings and independent endpoint UI are being completed. The native Season/Holiday adapters are not yet authoritative in the runtime. See [scheduler](scheduler.md) for active mode semantics and physical acceptance checks.

## Stage 4 — operating windows (v0.11.0-alpha.2)

From **Settings → Devices & services → Matrix Display → Configure**, choose Morning or Evening. Each form saves the entire selected window atomically. The other window and other options are preserved. Each endpoint has a reference, a local fixed time and a signed offset (minutes); only the fields relevant to the selected reference are used. Enter hours and minutes (zero seconds). The supported solar offset range is −720 to +720 minutes.

| Window | Start reference | Stop reference |
| --- | --- | --- |
| Morning | Sunrise −150 min | Sunrise +90 min |
| Evening | Sunset −90 min | Sunset +150 min |

These are defaults; your existing saved offsets, including custom values, take precedence during upgrade. The old four Number entities are retired; update any dashboard rows, scripts or automations that referenced them. Their former values remain in the scheduler Store for Alpha 1 rollback. Rollback restores that legacy schedule, not any new fixed-time settings; retired registry customizations may need to be recreated.

Examples:

- Fixed: 17:00 to 23:00; both endpoints use Fixed time.
- Mixed: Sunset −30 minutes to 23:00 local time.
- Overnight: 22:00 to 02:00; Stop resolves the following day.
- Disable a window independently without deleting its times.

The New Year’s Eve extension switch in the Evening options defaults to enabled: eligible New Year programming on December 31 can extend the configured window until 01:00 January 1, but never shortens a later configured end. Disabling the extension keeps the normal configured hours. Protected Hybrid policy remains unchanged. For overnight windows, calendar eligibility uses the actual local start date, except the previously defined protected-policy adjustments. If ordinary windows overlap, Weighted and unprotected Hybrid use the latest-started eligible window; Priority and protected Hybrid retain priority selection. They never combine two window lineups.

Equal endpoints are rejected; coincident resolved times, missing required solar events, or an ambiguous elapsed duration exceeding 25 hours leave that occurrence unresolved. Other valid windows remain usable. Repeated fall-back clock times use the first occurrence; nonexistent spring-forward clock times advance by the DST gap. Solar offsets are elapsed minutes.

Saved window settings apply live without restarting Home Assistant, reloading the integration, or changing manual overrides or renderer authorization. Active window changes replan immediately; inactive changes do not restart the current lineup. Consult the native Operating windows sensor: `configuration` describes saved endpoint references, `today` lists today's anchor-date occurrences and resolution status, `active_windows` and `next_window` show base configured windows, and `active_programming_window` shows the chosen plan including protected adjustments. The `errors` attribute identifies invalid saved settings. The example dashboard includes resolved times.

### Physical acceptance

1. Back up Home Assistant and retain the accepted v0.11.0-alpha.1 rollback tag.
2. Upgrade and confirm morning/evening values match the prior saved offsets. Verify playback remains equivalent and the old four Number entities are retired.
3. Configure a fixed evening window, a mixed solar/fixed window, and overnight 22:00–02:00. Verify resolved times in the sensor and guide. Restore your intended schedule after testing.
4. Disable and re-enable each window independently; verify the renderer stops at the final eligible stop or moves to another eligible window. Check live changes do not disturb manual playback or bypass authorization.
5. Verify changes persist after Home Assistant restart; check the New Year’s Eve extension switch and sensor value.
6. Verify Home Assistant logs, repairs and the native dashboard in Safari. No physical WLED/HA acceptance is implied by offline unit tests.

Alpha 2 continues using the accepted Alpha 1 eligibility and airtime defaults; native calendar mapping and editable lead-in/lead-out policy become active in Stage 5.

## Stage 5 — native calendar mappings (v0.11.0-alpha.3)

**Upgrade:** Existing operating windows, enable switches, authorization, scheduling mode, airtime factors and manual controls remain unchanged. Native civil holiday dates are no longer computed internally. Configure the required sources after upgrading; until then unmapped seasonal/holiday collections are ineligible for automatic playback. Jewish Calendar, Zodiac and astronomical notifications retain their existing independent provider logic, and all manually selectable holiday artwork stays available. Rollback to the published Alpha 2 tag restores its legacy date policy, without deleting Alpha 3 options.

### Selecting providers

1. Install or configure native [Season](https://www.home-assistant.io/integrations/season/) and [Holiday](https://www.home-assistant.io/integrations/holiday/) in Home Assistant if not already installed. You may have both meteorological and astronomical Season instances.
2. Open **Settings → Devices & services → Matrix Display → Configure → Season source**. Select the authoritative native Season sensor. The current reported season is used, including for overnight windows; the integration does not infer past/future season boundaries.
3. Open **Holiday mappings**, select a collection, choose its Home Assistant calendar, then select an exact event name and validate the lead-in/lead-out (whole days, 0–366). The event list is derived from that calendar’s all-day events; configure the actual holiday rather than an observed-day variant unless intentional. Repeat for the desired collections. Not configured removes the mapping. Leaving a collection unmapped does not remove artwork or change other mappings.
4. Existing per-collection scheduling switches still control enablement. An available calendar mapping alone does not enable a disabled collection.

Season selection requires the native Season registry platform. Alpha 5 permits enabled registered Home Assistant calendar entities for holiday mappings. Native Holiday sources are preferred; other calendars are read only when explicitly selected. Mapping entries may use different calendars. Multiple Holiday names combined with semicolons can be mapped either by the exact combined title or one complete semicolon-delimited name; matching is case-sensitive and never substring/fuzzy. Dates and exclusive all-day ends are taken from the native events. No date, locale, alternate calendar, or equivalent name is inferred. A public-holiday calendar may not offer every collection's event; choose an alternative Holiday calendar or Local calendar with the required all-day event, or leave the collection unmapped.

| Collection | Default lead-in | Default lead-out |
| --- | ---: | ---: |
| Christmas | 30 days | 12 days |
| New Year (map actual New Year's Day) | 6 days | 0 days |
| Easter, Halloween, Independence Day, Memorial Day, St Patrick, Thanksgiving, Valentine | 14 days | 3 days |

**Weighted / Hybrid** use the configured lead periods. **Priority** retains exact holiday dates, except Christmas's configured holiday season and the day before the mapped New Year event if lead-in permits. The Christmas/New Year profile is relative to the mapped dates; changing the lead periods can broaden or narrow eligibility. The seasonal portion of the Christmas profile goes to the configured current season, not necessarily winter. The New Year's Eve extension and protected evening are now relative to the day before the selected New Year event. Hanukkah continues to use native Jewish Calendar and sunset.

### Refresh and diagnostics

The selected calendars are queried for all-day events across 368 days before and 369 days after today, refreshed on initial setup, mapping changes (if uncached), six-hour renewals, and manually via Refresh providers. A five-minute retry check handles missing/stale data; current Season sensor state is read during the 15-second scheduler evaluation. A missing, unavailable or expired mapped provider excludes only dependent collections. A successful empty calendar and an unavailable calendar are distinct. Calendar queries are concurrent for selected independent calendars and bounded to 60 seconds each. Alpha 5 splits the range at local New Year boundaries so providers that retrieve only the endpoint years cannot omit the intervening year. All intervals must succeed before a calendar is marked ready; duplicate boundary events are removed. The integration does not automatically substitute another instance.

Native **Schedule sources** sensor attributes:
- `season`: selected entity, current value and status.
- `holidays`: chosen calendar, exact name, lead-in/out, status, eligibility for today and current/next matching event.
- `configured_count`, `ready_count`, `errors`, `source_errors`.
- Status values include unmapped, unavailable, event_not_found, ready and invalid. A source with valid matching events may be ready even when today's date is outside its eligibility period.

### Physical acceptance for Alpha 3

- Install native Season and Holiday integrations if needed; choose the intended Season sensor.
- Map Christmas and New Year to the actual event names from the selected calendar, using the default lead days. Confirm the Schedule sources sensor shows ready.
- On Christmas Day, New Year is not eligible with the default lead-in; Christmas keeps its accepted dominant weight, with the selected season as appropriate. Test other holidays with actual calendar events, or review event mapping diagnostics and lead settings without changing the system clock.
- Confirm existing operating windows and factors persist. Test source removal/unavailability, independent provider isolation, source recovery, mapping removal, and manual playback.
- Verify both New Year protection and Hanukkah candle-night policy at their relevant dates; protected behavior is covered offline but future real-world date cases may require later observation.
- Restart Home Assistant and confirm mappings persist. Verify no HA setup/repair warnings or Safari errors.

Alpha 4 will add additional configurable policies and the optional All-Day Holiday Showcase; they are not part of this release.

## Stage 6 — Holiday Showcase (v0.11.0-alpha.4)

The master **Holiday showcase** switch starts Off. Open Matrix Display → Configure → Holiday showcase, choose a mapped holiday collection, and enable its policy. Christmas is preconfigured for Replace, 15–30 minute start-to-start intervals and a five-minute duration. Other civil holidays are disabled by default. Only the actual native all-day event dates are eligible, including each day of a multi-day event; lead-in and lead-out do not enable the showcase. Hanukkah continues to use the native Jewish Calendar sunset/candle-night policy, not a civil all-day showcase.

- Replace: the all-day guide takes precedence over normal windows; idle gaps restore the pre-render WLED state.
- Supplement: scheduled slots overlapping any resolved normal operating window are omitted, even if that window has no eligible collection. The normal scheduler owns its windows.
- Protected Hanukkah candle-night and New Year's Eve windows always take precedence; their known intervals are excluded from the showcase guide. Unavailable calendar sources fail closed.
- The guide starts at local midnight and never extends past the next local midnight. Cadence is seeded by controller, date and policy; elapsed time is used on DST days. A scene loops for its slot; renderer setup/restoration consumes a small part of the slot. Restart resumes the currently eligible slot, not missed scenes. Next skips the remainder of the current showcase; its in-memory skip is not persisted across a restart. No notification insertions occur during showcase programming or idle gaps.
- Compatible overlapping holiday policies share equal-duration slots using existing effective weights. If policies conflict, higher collection priority chooses the cadence; equal priorities use a stable name tie-break. Priority mode chooses one eligible collection.
- Renderer authorization, Automatic scheduling, collection enable switches and manual override remain authoritative. Turning on showcase does not itself authorize the renderer or clear manual override. Gaps do not send LED-off commands; if WLED was already on, it returns to that state. For a dark idle baseline, turn the native WLED main light off before automatic rendering begins (and avoid other writers).
- Configure → Collection priority adjusts Priority mode and competing protected Hybrid/showcase priorities. Use native airtime-factor numbers for weighted scheduling. Configure → Astronomical notices controls lookahead (0–14 days), lookback (0–3 days), cooldown (0–1440 minutes), solar/lunar weight (percent), and the relative no-notice weight. Existing defaults are retained. Zero source weight suppresses notices from that source.

Native entities on the Yard West example: `switch.yard_west_matrix_holiday_showcase`, `sensor.yard_west_matrix_holiday_showcase`. Entity IDs depend on the configured device name and registry. The sensor exposes the daily planned slots, next start, status, behavior and policy; the existing programming guide exposes the effective active schedule. See dashboard example.

### Physical acceptance

1. Upgrade from Alpha 3 through HACS; restart and confirm existing mappings and weights are preserved. Showcase switch should default Off.
2. Enable showcase on a mapped holiday occurring today (do not change HA's clock). Confirm idle gaps, five-minute scene slots, 15–30 minute planned starts, no immediate scene repeat and next start in the sensor.
3. Confirm normal windows remain in Supplement and are replaced in Replace; protected windows take precedence.
4. Confirm manual Stop and renderer authorization suppress writes, Resume returns to the current time slot, and WLED restores baseline state in idle gaps.
5. Restart during an eligible slot/gap: guide stays the same, no catch-up playback. On a non-holiday verify normal weighted programming returns.
6. Adjust collection priorities and notice options; confirm persisted values and unchanged existing scheduling controls. Test native options forms and dashboard in Safari.

Configuration import/export and one-click reset are deferred. Existing Alpha 3 remains the rollback tag; Alpha 4 options are ignored by Alpha 3.

## Stage 7 — Holiday mapping improvements (v0.11.0-alpha.5)

### Automatic mapping
1. Open Matrix Display → Configure → **Automatically map holidays**.
2. Select the calendar to search. A sole native Holiday calendar is preselected; if there is more than one, explicitly choose the correct one.
3. Review the suggested collections and exact provider event names. Deselect any unwanted proposals, then Submit to save. Existing mappings (including malformed entries needing repair) are not overwritten. Default lead times are unchanged.
4. For remaining collections, use **Holiday mappings**, select a collection and Submit; the next form displays calendar entities. Choose the calendar, Submit, and select an exact all-day event. Native Holiday calendars are identified in the picker; other Home Assistant calendars can supply missing holidays.
5. If a holiday is absent from a public-holiday calendar, add its all-day event to an appropriate Local calendar and map that calendar manually. Date source is the chosen event, not a fallback formula.

Automatic matching is explicit and reviewable, not performed silently on startup. Only a unique exact English holiday-name alias (case/spacing/apostrophe normalized for discovery) is suggested. The provider's exact spelling is stored for runtime matching. Observed-day labels, ambiguous aliases, and unknown/localized titles require manual selection. Calendar selection and event reads do not themselves authorize rendering or modify the calendar.

### Physical acceptance
- Upgrade from Alpha 4; existing mappings and scheduler settings remain intact.
- In Automatically map holidays, confirm the expected calendar is selectable and the review lists real events (for example Christmas Day and New Year's Day).
- Submit selected suggestions; check Schedule sources shows the new mappings and accurate current-year dates. Existing mappings remain unchanged.
- Select a collection through Holiday mappings and confirm the next screen allows a different Home Assistant calendar and exact event. Confirm absent/unavailable calendars produce visible errors rather than silently removing a mapping.
- Verify Alpha 4 showcase and ordinary programming on the current/next mapped holiday. Test the native forms in Safari.
