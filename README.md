# Matrix Display — v0.3.0


<p align="center"><img src="custom_components/matrix_display/brand/icon.png" width="128" height="128" alt="Matrix Display brand icon"></p>

Read-only development scaffold for migrating Yard West Matrix v1.8.6.2 to a HACS custom integration. Diagnostic writes now require explicit Renderer enabled authorization. Leave disabled during normal legacy playback.

## Installation
Add the repository to HACS as a custom Integration repository, download, restart HA, then add Matrix Display via Settings > Devices & services. For manual testing copy custom_components/matrix_display into /config/custom_components/ and restart. Choose an existing native WLED entry, accept mDNS discovery, or enter a hostname manually. Native 2D geometry and rectangular segments are detected automatically. Manual dimensions are available for controllers without reported 2D geometry. Reconfigure the entry to change host or segment; the MAC must remain unchanged. Check firmware, pixel count and dimensions diagnostic sensors. Duplicate MAC addresses are rejected. Unload/remove the entry to stop polling.

## Scope
Manual setup, mDNS discovery, native WLED entry selection, read-only GET /json validation, native 2D geometry and segment selection, stable device identity, reconfiguration, 60-second diagnostics polling and unload. One Matrix entry per WLED MAC. Six diagnostic displays; no production library, scheduler, providers or frontend yet. Existing YAML remains authoritative. The approved Matrix Display brand assets are bundled in `custom_components/matrix_display/brand/` (256×256 and 512×512 transparent PNGs). Home Assistant 2026.3 and later supports bundled custom integration images. The legacy HACS brands check is still skipped; no upstream brand submission is needed for current Home Assistant installations. GitHub workflows and Home Assistant runtime have not been exercised locally.

See docs/migration.md for the feature parity roadmap.

## Diagnostic renderer safety
Stop legacy playback and disable its scheduler before enabling Renderer enabled. Select a display, duration (5–60 seconds), and Play. Stop or disable to cancel; authorization resets on reload. Tests use brightness 64/255 and an existing native 2D segment (up to 1024 pixels). Full matrix requires one matching existing segment. No segment geometry or presets are modified. Restoration is best effort for selected state, not exact frozen pixels or elapsed effects. External clients are not locked out. Network errors can delay stop/restoration. Never use manual geometry fallback for writes. Resume legacy scheduling only after disabling the renderer.
