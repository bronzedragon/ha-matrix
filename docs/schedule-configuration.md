# Configurable scheduling — v0.11.0

Implementation stage 1: pure configuration model and validation. Runtime cutover follows in a separate change; v0.10.6 remains the accepted runtime.

Each controller stores two operating windows (morning/evening), each with independent start/stop endpoint objects. Endpoint modes are fixed, sunrise, sunset; relative modes carry a signed minute displacement local to that endpoint. Equal endpoints are invalid. Stop before start resolves against the following local date, including recalculating solar anchors for that date. Missing solar anchors invalidate the affected window only.

Season eligibility comes from the selected native Season sensor, discovered by entity registry integration platform. Holiday eligibility comes from selected native Holiday calendar entities and exact event summaries; all-day event end dates are exclusive. No internal holiday algorithms or fallback dates. Jewish Calendar remains the source for Hanukkah and its nightly artwork. Missing or ambiguous provider selection is never silently substituted.

Configuration defaults migrate prior offsets and weights without fixing dates. Calendar mappings and season source require explicit selection. Configuration values must be validated before persistence. User settings must not bypass renderer authorization, protected playback policy, manual override or restoration.

Subsequent stages: provider discovery and calendar cache; configuration UI and persistent runtime wiring; configurable notification policy; migration of retired global offset entities; regression and physical acceptance.

## Stage 2 — native provider adapters

`calendar_sources.py` discovers enabled native Season sensors and Holiday calendars by registry platform, including temporarily unavailable sources in selection choices. Explicit selected entities never fall back to another instance. Holiday events are normalized to exact summaries and exclusive all-day dates, deduplicated, cached independently per entity, and invalidated on query failure, unavailability, removal or seven-hour expiry. Query coverage is 368 days before and 369 days after the current local midnight, supporting configured lead windows up to 366 days. Queries are bounded to 60 seconds per calendar. An empty successful calendar differs from unavailable data. The adapter exposes event summary choices and read-only records for the next UI stage. Existing Providers owns the adapter and closes it on unload; refresh is deliberately not scheduled until runtime/configuration wiring is added. No provider count or accepted runtime behavior changes in this stage.


## Stage 3 — weighted programming runtime (v0.11.0-alpha.1)

The automatic scheduler now allocates elapsed airtime to individual animations and exposes persisted per-collection airtime factors. The existing date eligibility and solar-offset controls remain the migration defaults while the calendar mappings and independent endpoint UI are being completed. The native Season/Holiday adapters are not yet authoritative in the runtime. See [scheduler](scheduler.md) for active mode semantics and physical acceptance checks.
