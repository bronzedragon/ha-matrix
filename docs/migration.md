# v0.10.0 migration and parity audit

Baseline: Yard West Matrix v1.8.6.2, 75 production displays, 16 playlists, 16 schedules, 92 legacy selector options (historical inventory). The original YAML tree is not included in this repository; the converted archive and importer are retained. A fresh line-by-line legacy comparison and physical cutover are not certified by this audit.

## Parity inventory
| Capability | Native implementation | Evidence / limitation |
|---|---|---|
| 75 displays, 16 collections | production_library.zip | Existing checksum and 652 stored frames / 437 PNG tests |
| 16 playlists and schedules | playlists.json / schedule_rules.py | Catalog and rule tests; compare custom legacy settings manually |
| Native scrolling text | renderer.py | Preserve effect settings; native text static preview is textual |
| Menorah and Dreidel | production.py | Eight nights; 18s spin / 12s result |
| Scheduling and manual ownership | playlist.py | Priority, Weighted, Hybrid; manual stop/resume; persisted enable flags |
| Astronomy | providers.py / notifications.py | Existing provider/filter tests; 14 days before to 3 after |
| Adaptive preview | preview.py / liveview.py / frontend | v0.8.6 physical acceptance; test after legacy removal |
| Legacy 92 selector options | separate native display/playlist selectors | Not a direct count comparison; exact legacy list required |
| Brightness | renderer.py | Fixed development brightness 64/255; dynamic overrides deferred |
| Multiple controllers | config flow / per-entry storage | Full multi-controller acceptance deferred to v1.0.0-rc1 |

## WLED entity ownership
Reference: https://www.home-assistant.io/integrations/wled/
Retired Matrix sensor unique-ID suffixes: _version and _count. Replace firmware sensor references with the native WLED update entity installed_version attribute; replace pixel count references with WLED LED count sensor. Select actual entities by device in HA rather than guessing entity IDs. LED count is the entire controller, not a selected segment. Matrix dimensions, native 2D mode, selected segment and 2D segment count remain. All other Matrix entity IDs are unchanged. Cleanup matches config entry, platform, sensor domain and exact MAC-derived unique ID; no native WLED entities are removed. Registry cleanup is automatic at setup even if native WLED is not installed; install native WLED to restore access to these diagnostics. Raw controller identity/count/version remain internal for validation.

## Cutover
1. Back up HA configuration, entity registry, legacy packages, previews and dashboard YAML. Export actual entity IDs and search automations, scripts, templates and dashboards for retired sensors and legacy references.
2. Disable legacy scheduler and stop legacy playback. Disable Matrix authorization before moving packages. Keep native WLED and astronomy providers.
3. Upgrade Matrix Display to v0.10.0 and restart; confirm the four geometry diagnostics and no retired duplicate sensors.
4. Map legacy scripts to display select plus Play/Stop buttons, playlists to playlist select plus Play playlist/Next display, scheduler controls to automatic scheduling and collection switches. Set duration, offsets, mode, enabled collections and notification filters manually; no automatic YAML settings import.
5. Replace old preview card with custom:matrix-adaptive-preview-card and actual display/playback-state entity IDs. Remove standalone matrix_liveview only after confirming no other consumers; remove only its own legacy resource, not the new Matrix resource.
6. Move legacy package files outside included directories (do not delete backups); run HA configuration check and restart. Verify no unresolved automation/template references.
7. Enable renderer, test manual playback and restoration, then enable automatic scheduling. Verify restart persistence, eligible windows, protected holidays, manual override and astronomical notices.

## Rollback
Disable both Matrix switches, stop playback and wait for WLED restoration before restoring legacy files/resources. Restart and validate configuration before enabling legacy scheduling. Never run both writers. Restoring an older integration may recreate retired sensor entries; restore registry backup if exact old entity IDs are required.

## Release gates
Automated tests, HACS/hassfest, actual legacy reference inventory, configuration check after removing packages, successful physical cutover and rollback test. No claim of complete legacy parity until these are verified.
