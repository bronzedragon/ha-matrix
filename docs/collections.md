# Production display collection data

Source: Yard West Matrix v1.7.3 consolidated archive plus incremental patches through v1.8.6.2, applied in version order. The bundled ZIP contains 16 JSON files, a schema-1 manifest and 437 original preview PNGs. There are 75 display definitions, 652 stored pixel frames and ten native text displays. The six original diagnostic displays remain in registry.py.

Each display contains its stable legacy script suffix (id), original name, collection, kind, fixed canvas [20,20], frame sequence, default frame_ms and optional frame_durations_ms, original WLED pixel token streams, optional night or random frame maps, native effect settings and preview stem. No HA template or YAML script is executed. Frame commands are preserved verbatim, including the ChristmasTree mixed range/sequential notation. The renderer selects an existing segment and applies the safe allowlist of text settings, never copying geometry changes or legacy segment-deletion commands.

Zodiac constellation artwork derives from the D3-Celestial project (https://github.com/ofrohn/d3-celestial), as documented in the original v1.8.5 collection. The original artwork and preview bytes are retained. The adaptive preview frontend and all automatic playlist/schedule/notification logic are deferred to later milestones.

## Reproduce the library
Extract the original consolidated and incremental archives in order into a staging directory. Run (with PyYAML installed):

```sh
python custom_components/matrix_display/legacy_import.py staging/packages/matrix staging/www/matrix matrix_display_collections
zip -r custom_components/matrix_display/collections/production_library.zip matrix_display_collections
```

The importer validates all frames and requires exactly 75 distinct display names in 16 collections. It does not alter source files or execute expressions. It writes to a new directory atomically. When intentionally replacing the archive, regenerate its expected SHA-256 in tests/test_production.py and rerun tests. Runtime uses the bundled ZIP directly, without extraction. Manual playback is limited to 20 × 20 for original artwork; there is no resampling. WLED physical playback and HA platform behavior require acceptance testing.

## Hebrew Hanukkah greeting (v0.10.3)
The generated hanukkah_text_hebrew display preserves the original 75-display archive. Original bitmap glyphs render the Hebrew greeting in RTL visual order, punctuation at left, moving one column right every 120 ms. Blue and white on black, 14 pixels high, clipped to 20 x 20. No font upload or firmware change. Idle preview is a cropped frame; live preview streams the greeting. Both variants appear in the Hanukkah playlist, now 1080 seconds. Move the asset into the Hanukkah package in v0.11.0.

## Heebo typography (v0.10.4)
The Hebrew greeting now uses a 99 x 13 monochrome ribbon rendered from the supplied Heebo variable font, weight 700, 19 px, with Pillow/RAQM RTL shaping and coverage threshold 100/255. The bitmap is centered vertically with a one-pixel top/bottom difference, white upper rows and blue lower rows. 120 frames at 120 ms give a nominal 14.4-second cycle. No font file or font dependency is distributed. Heebo is licensed under SIL Open Font License 1.1 (https://scripts.sil.org/OFL). The original font is available from https://github.com/google/fonts/tree/main/ofl/heebo. The generated text image is an output of the font, not a redistributed font.

## Shared Hanukkah gradient (v0.10.5)
Both greetings use a 32-frame vertical cosine gradient from RGB 36,104,255 to 255,255,255. Color phase advances each 120 ms step. English uses a compact uppercase Latin bitmap instead of the native WLED effect, preserving its archive ID and name. Hebrew retains its existing bitmap. English scrolls left and Hebrew right. The archive and playlist slots remain unchanged. Both idle previews use cropped gradient frames.

## Original Cloud color pattern (v0.10.6)
Supersedes v0.10.5. English uses the unchanged archived native settings, pal=7, sx=128, ix=128, o1=false. WLED v16.0.1 FX.cpp scrolling text advances the palette index by one per scroll step, uses uniform character color when gradient is disabled, and maps speed 128 to about 150 ms. Hebrew emulates that behavior with the FastLED Cloud 16-entry palette and linear non-wrapping interpolation, preserving its rightward motion and bitmap. The palette phase continues independently of ribbon loops during playback. Controller palette blending, gamma, transitions and frame cadence may differ; physical comparison is required. Sources: https://github.com/wled/WLED/blob/v16.0.1/wled00/FX.cpp and https://fastled.io/docs/d3/d4f/group___predefined_palettes_ga87035362d30149da93d150cfd968bc61.html
