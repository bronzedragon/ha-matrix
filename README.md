# Matrix Display — v0.1.0

Read-only development scaffold for migrating Yard West Matrix v1.8.6.2 to a HACS custom integration. No WLED write requests are implemented. Keep existing YAML packages enabled.

## Installation
Add the repository to HACS as a custom Integration repository, download, restart HA, then add Matrix Display via Settings > Devices & services. For manual testing copy custom_components/matrix_display into /config/custom_components/ and restart. Enter the WLED hostname, display name and dimensions. Dimensions must match the total WLED LED count (single full-device matrix only for this milestone). Check firmware, pixel count and dimensions diagnostic sensors. Duplicate MAC addresses are rejected. Unload/remove the entry to stop polling.

## Scope
Manual setup, read-only GET /json/info validation, stable device identity, 60-second diagnostics polling and unload. No automatic discovery, playback, scheduler, providers or frontend yet. Existing YAML remains authoritative. HACS validation temporarily ignores brands until a brand icon is submitted. GitHub workflows and Home Assistant runtime have not been exercised locally.

See docs/migration.md for the feature parity roadmap.
