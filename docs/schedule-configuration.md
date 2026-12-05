# Configurable scheduling — v0.11.0

Implementation stage 1: pure configuration model and validation. Runtime cutover follows in a separate change; v0.10.6 remains the accepted runtime.

Each controller stores two operating windows (morning/evening), each with independent start/stop endpoint objects. Endpoint modes are fixed, sunrise, sunset; relative modes carry a signed minute displacement local to that endpoint. Equal endpoints are invalid. Stop before start resolves against the following local date, including recalculating solar anchors for that date. Missing solar anchors invalidate the affected window only.

Season eligibility comes from the selected native Season sensor, discovered by entity registry integration platform. Holiday eligibility comes from selected native Holiday calendar entities and exact event summaries; all-day event end dates are exclusive. No internal holiday algorithms or fallback dates. Jewish Calendar remains the source for Hanukkah and its nightly artwork. Missing or ambiguous provider selection is never silently substituted.

Configuration defaults migrate prior offsets and weights without fixing dates. Calendar mappings and season source require explicit selection. Configuration values must be validated before persistence. User settings must not bypass renderer authorization, protected playback policy, manual override or restoration.

Subsequent stages: provider discovery and calendar cache; configuration UI and persistent runtime wiring; configurable notification policy; migration of retired global offset entities; regression and physical acceptance.
