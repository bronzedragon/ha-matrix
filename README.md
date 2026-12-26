# Matrix Display — v0.11.0-alpha.5 holiday mapping improvements

Matrix Display extends Home Assistant's native WLED integration with seasonal artwork, native animation playback, weighted schedules, astronomical notifications and an authenticated adaptive preview. Based on Yard West Matrix v1.8.6.2. v0.10.6 remains the prior rollback baseline. v0.11.0-alpha.1 passed user-reported physical acceptance on 2026-12-25; Alpha 2 adds independent native Home Assistant operating-window configuration. Alpha 3 uses explicit native Season and Holiday mappings to determine eligible collections; physical acceptance is pending. Alpha 4 adds optional all-day holiday showcases, native collection priority and astronomical notice settings. Alpha 5 repairs calendar selection and adds reviewed automatic mappings; physical acceptance is pending.

## Installation
Add this repository to HACS as a custom integration, download, restart Home Assistant, and add Matrix Display via Settings > Devices & services. Install native WLED for hardware controls and telemetry. Select its existing entry, accept mDNS discovery, or enter a host manually. One Matrix entry per MAC; reconfiguration retains identity. Native 2D geometry and a compatible existing segment are required for writes. The bundled production collection currently requires 20 × 20.

## Ownership
Use native WLED for lights, effects, firmware/update information, LED count, electrical/network telemetry, presets and device restart. Matrix Display provides artwork, renderer authorization, playback and scheduling controls, calendar notifications, matrix geometry and live previews. Direct controller access remains necessary for pixel frames and safe restoration; native WLED is recommended, not a mandatory dependency.

## Safety and migration
Disable legacy scheduling and stop legacy playback before enabling Matrix renderer authorization. Both authorization and automatic scheduling persist after they are explicitly set. Both On may resume eligible scheduled playback after restart. Never allow two playback engines to write the same controller. Restoration is best effort, not exact frozen pixels or elapsed effects. See [migration guide](docs/migration.md) before cutover.

## Library and dashboard
75 original production displays, one generated Hebrew greeting, six diagnostics and eight lunar displays (90 on a compatible 20 × 20 matrix), 16 playlists and 16 schedules. Bundled library needs no legacy YAML at runtime. Native text uses WLED scrolling text; Hebrew Hanukkah emulates the original Cloud palette using pixel rendering; all eight Menorah nights and original Dreidel timing are preserved. Adaptive preview resource is installed automatically; refresh the browser after upgrades. See [dashboard](docs/dashboard.md), [weighted programming scheduler](docs/scheduler.md), [providers](docs/providers.md), [notifications](docs/notifications.md), [collections](docs/collections.md) and [lunar artwork](docs/lunar-artwork.md).

## Operating windows

Open **Settings → Devices & services → Matrix Display → Configure** and select Morning or Evening. Enable or disable each window, and independently choose a fixed local time, sunrise, or sunset for Start and Stop. Solar references accept signed minute offsets. Existing offsets migrate unchanged; overnight windows and the optional New Year’s Eve extension are supported. The native Operating windows sensor shows the resolved times. See [configuration and rollback details](docs/schedule-configuration.md#stage-4--operating-windows-v0110-alpha2).

## Native holiday and season scheduling

**Upgrade action required:** Alpha 3 removes internal civil-holiday calculations and fixed seasonal date ranges. Existing operating windows, collection enable switches, weights and playback preferences are preserved. Add native [Season](https://www.home-assistant.io/integrations/season/) and [Holiday](https://www.home-assistant.io/integrations/holiday/) integrations if needed, then open Matrix Display → Configure → Season source and Holiday mappings. Explicitly select a Season sensor. In Alpha 5, use **Automatically map holidays** to select a calendar, review exact standard holiday-name matches, and save them together. Use **Holiday mappings** to choose a calendar and exact all-day event for an individual collection; enabled Local and other Home Assistant calendars are supported. Observed-day variants and ambiguous names are never selected automatically. Existing mappings are preserved. No unmapped or unavailable provider is silently substituted. Manual playback remains available.

See [native calendar configuration and acceptance](docs/schedule-configuration.md#stage-5--native-calendar-mappings-v0110-alpha3). The new Schedule sources sensor reports mapping and provider health.

## All-Day Holiday Showcase

In Matrix Display → Configure → Holiday showcase, choose a civil holiday, enable its policy, set the start-to-start interval and scene duration, and choose Replace or Supplement. Christmas is preconfigured for 15–30 minutes and five-minute scenes; the separate native Holiday showcase switch defaults **Off**. Enable it only after configuring native Holiday mappings and disabling competing legacy playback. Renderer authorization, automatic scheduling and collection enable switches still apply. The daily guide uses actual mapped dates, not lead-in/out periods. Between scenes the renderer restores its previous WLED state. It does not force otherwise-on lights off. Hanukkah candle nights and New Year's Eve protected programming take precedence; Jewish Calendar remains independent.

Collection priority and astronomical notice policies are also configurable in the native options flow. Existing airtime-factor entities continue to control weighted scheduling. See [showcase configuration and acceptance](docs/schedule-configuration.md#stage-6--holiday-showcase-v0110-alpha4).

## Roadmap

| Version | Milestone | Status |
| --- | --- | --- |
| v0.10.6 | Production pre-release baseline | Accepted |
| v0.11.0-alpha.1 | Time-weighted programming engine, Christmas/New Year overlap correction, native weight factors | Accepted prerelease |
| v0.11.0-alpha.2 | Native configurable operating windows | Physical acceptance pending |
| v0.11.0-alpha.3 | Native Season and Holiday mappings | Physical acceptance pending |
| v0.11.0-alpha.4 | All-Day Holiday Showcase and configurable policy | Physical acceptance pending |
| v0.11.0-alpha.5 | Calendar picker, year-complete queries and reviewed automatic mappings | Physical acceptance pending |
| v0.11.0 | Configurable calendar and notification policy | In progress |
| v0.11.1 | Interactive programming guide | Planned |
| v0.12.0 | Decouple images and animations into installable sub-packages | Planned |
| v0.13.0 | Dynamic brightness overrides | Planned |
| v1.0.0-rc1 | Multiple matrix controllers | Planned |
| v1.0.0 | Production release | Planned |

See [development roadmap](docs/roadmap.md) for milestone scope and acceptance requirements.
