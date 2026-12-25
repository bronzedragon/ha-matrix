# Configurable scheduling — v0.11.0

Implementation stage 1 established a pure configuration model and validation. Stages below describe the runtime cutover. Native calendar mappings are planned for a subsequent alpha.

Each controller stores two operating windows (morning/evening), each with independent start/stop endpoint objects. Endpoint modes are fixed, sunrise, sunset; relative modes carry a signed minute displacement local to that endpoint. Equal endpoints are invalid. Stop before start resolves against the following local date, including recalculating solar anchors for that date. Missing solar anchors invalidate the affected window only.

Planned calendar policy: Season eligibility comes from the selected native Season sensor, discovered by entity registry integration platform. Holiday eligibility comes from selected native Holiday calendar entities and exact event summaries; all-day event end dates are exclusive. No internal holiday algorithms or fallback dates. Jewish Calendar remains the source for Hanukkah and its nightly artwork. Missing or ambiguous provider selection is never silently substituted.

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

Native Season/Holiday mappings, editable lead-in/lead-out policy and configurable notification policy remain subsequent stages. Alpha 2 continues using the accepted Alpha 1 eligibility and airtime defaults.
