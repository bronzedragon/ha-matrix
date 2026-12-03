# Migration inventory
Baseline: v1.8.6.2, 75 displays, 16 playlists, 16 schedules, 92 selector options. Counts are expected baseline, not implemented here.

- v0.2: WLED discovery, identity, segment and 2D capability checks, device options.
- v0.3: asynchronous renderer, cancellation, native scrolling initialization, variable frame timing.
- v0.4: migrate graphics, previews, holiday and seasonal collections; verify all 75 display registrations.
- v0.5: playlist and Priority/Weighted/Hybrid scheduler, manual ownership, restart recovery, morning sunrise -150/+90 min and evening sunset -90/+150 min windows, protected holiday playback.
- v0.6: native Zodiac, Jewish Calendar, Sun, Solar Astronomy providers. No duplicated calculations.
- v0.7: solar notices within normal rotation only; local eclipse filtering, 14 days before through 3 after, 15-minute cooldown, no daytime activation. Preserve Dreidel 18s spin/12s result.
- v0.8: Safari adaptive PNG/live preview, authenticated WebSocket backend.
- v0.9+: lunar collection, multiple controllers, brightness overrides, feature-parity acceptance.

Cutover: disable legacy automatic scheduling and playback before enabling any future write-capable integration. Preserve backup of packages and assets. v0.1 is read-only and can coexist safely.
