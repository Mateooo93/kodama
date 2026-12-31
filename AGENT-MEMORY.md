# Agent Memory — Kodama

> **UNIFIED AGENT MEMORY PROTOCOL**
> Append-only. Read on start. Write on end. Commit + push.
> Format: `## YYYY-MM-DD HH:MM — agent-name`

---

## 2026-12-28 21:30 — Codex
First entry. Project initialized.

---

*New entries go BELOW this line. Do not edit above.*

## 2026-12-28 21:37 — Codex
Published the launch film in `docs/film.mp4` with its poster in `docs/film.jpg`. Verified decoding, matching audio, and HTTP 206 from GitHub Pages. Shortened `README.md` from 365 to 39 lines and moved detailed instructions and the gallery to `GUIDE.md`. Updated `docs/index.html` links and checked local targets.

**Next** Keep install URLs in the README, guide and site in sync at the next release.

## 2026-12-28 22:09 — Codex
Fixed blocky glow patches in Rush and five other scenes. Lighting in `kodama_viz/canvas.py` and `kodama_viz/halo.py` now shades only foreground dots. Added coverage in `test_viz.py` and `test_upgrades.py`. All 63 tests and 360 installed Rush frame checks passed.
**Next** Include the fix in the next release and refresh affected previews when the gallery is updated.

## 2026-12-29 02:25 — Codex
Published and installed v1.7.1 at `a1460e3`. Re-rendered all 14 GIFs in `docs/` and the terminal scenes in `docs/film.mp4` using the original launch soundtrack. Kept the 1080p60 master separate from the 720p30 web copy. Confirmed audio matches the original, frame timing, 63 installed-wheel tests, both public release assets, live video samples and website install links.
**Next** For future visual updates, regenerate the film and gallery together and check the Auto transitions and twelve-view montage.

## 2026-12-30 02:01 — Codex
Rebuilt motion, timing and Auto with perception, scenes and Auto agents. Installed the 1.8.0 wheel locally. See GUIDE.md for research and docs/vortex.gif and docs/tide.gif for previews. Legacy modes map to their replacements.
- Passed 76 tests and an installed terminal check for Auto, 7, 0, u and q. test_engine.py exercises irregular input reads and 22 rapid kicks under a climbing lead.
- Launch soundtrack replay used for tuning, ±60 ms match window. Previous 65/78 scripted kicks with 2 extra, now 74/78 with 4 extra, median matched delay 33 ms before display. Rush handoff began at 42.69 s.
- **Next**: Try independent music and measure physical display latency before release. Stable links remain on 1.7.1.

## 2026-12-30 02:04 — Codex
Replaced Tide with Phoenix on 0 and in Auto. Updated kodama_viz/kinetic.py and docs/phoenix.gif, with Tide and Sakura aliases for saved configurations. Reinstalled 1.8.0 locally. Passed 77 tests and checked 0 and Auto in a 62×18 terminal.
**Next** Include Phoenix in the next public release.

## 2026-12-30 02:12 — Codex
Published v1.8.0 at 3d825c4 via Actions run 52652221698. Verified 77 tests, both public asset digests, clean wheel install and Pages version. Updated action pins and tested duplicate protection in run 52652378131.
**Next** Follow CONTRIBUTING.md for future version bumps. The workflow in .github/workflows/release.yml publishes on main and supports manual retries.

## 2026-12-30 18:25 — Codex
Upgraded all twelve views with the spectra, celestial and worlds agents. Added a continuous, tempo-corrected sweep and separate real kick recoil in kodama_viz/music.py. GUIDE.md links the timing research. Installed the main-branch wheel from dist/motion locally without bumping the published version.
- Passed 86 tests and installed terminal checks for 12 modes and Auto. Synthetic pulse replay from 72–180 BPM put peak clock speed within 15 ms across the last eight beats of each 18-beat run. This excludes hardware and display latency.
- Local comparison reel at ~/.codex/visualizations/2026/12/21/01a29906-4ea8-7e51-8652-b21d22d9d1fa/Kodama-Motion.mp4 (51.2 s, fixed scene order).
**Next** Check real-world output latency and refresh public previews at the next release.

## 2026-12-30 18:39 — Codex
Restored pre-sweep motion after feedback that the predicted pulse felt disconnected. Added short-window bass contrast, no local queue hold at zero delay, faster Auto drop fades and brighter scene palettes. Installed dist/sync locally on the 1.8.0 version line. No public release.
- 80 tests passed including all twelve rendered views with a real vs omitted synthetic kick. Verified installed CLI switches between Auto and every view. Launch soundtrack median peak for the new bass response 33 ms vs 57 ms for the existing smoothed impact. Neither measures physical output latency.
- Local preview at ~/.codex/visualizations/2026/12/21/01a29906-4ea8-7e51-8652-b21d22d9d1fa/Kodama-Sync.mp4 with Violet filter.
**Next** Check perceived sync on varied music before publishing another version.

## 2026-12-30 22:33 — Codex
Installed larger foreground dots for seven Braille scenes in direct Foot sessions with small cells. See kodama_viz/sixel.py and GUIDE.md. Verified Foot autodetection from the wheel and 84 tests. Private 93×41 Foot session captured 150 frames for ~/.codex/visualizations/2026/12/21/01a29906-4ea8-7e51-8652-b21d22d9d1fa/Vortex-Foot.mp4.
**Next** Check performance on larger terminals before the next release.

## 2026-12-30 22:43 — Codex
Installed dist/perf on the 1.8.0 version line. Declared Sixel raster dimensions up front, switched to 2×2 dots and batched scene geometry with NumPy. See GUIDE.md. No release.
- 85 tests passed. Installed CLI smoke passed for Auto and all 12 views. In 93×41 Foot, alternating old and installed versions for ten redraws of a fixed soundtrack frame, median build through terminal response fell from 35.32 to 18.85 ms for Rush and 36.78 to 13.08 ms for Singularity. All seven dot views improved. Other views varied slightly.
- Screenshots in ~/.codex/visualizations/2026/12/21/01a29906-4ea8-7e51-8652-b21d22d9d1fa/Vortex-Fine.png and Vortex-Before.png.
**Next** Profile Saturn and larger windows separately before the next release.

## 2026-12-30 22:55 — Codex
Prioritized Steady. Built and verified Blood 0.0.28 kernels for phase alignment and shared spectrum response. Installed dist/blood locally on 1.8.0 with the native library under ~/.local/lib/kodama/. See GUIDE.md for rebuilding. No release.
- Preserved narrow peaks, smoothed presentation between audio hops and reduced particle density toward the earlier look. Steady median build time on a 93×41 soundtrack replay went from 3.01 ms to 2.22 ms. This excludes terminal/display latency.
- Native suite 89 passed, NumPy suite 88 passed and native-only check skipped. Installed CLI smoke covered all views and Auto.
**Next** Check perceived Steady response on varied live mixes before tagging.

## 2026-12-30 23:00 — Codex
Installed dist/rust on 1.8.0 with native Blood audio and Rust rendering. Boosted loudness contrast in Steady and Eclipse. Rust renders both bar views and handles final dot-to-ANSI output for the six Canvas scenes. See GUIDE.md for compilation. Release CI now compiles the installed Rust source for tests. No new release.
- 91 tests passed, including 48 renderer parity comparisons. Verified installed CLI switches between Auto and all 12 views. In paired 93×41 soundtrack replays median Steady frame generation fell from 3.51 to 0.60 ms versus Python with contrast disabled. Excludes terminal and physical display latency.
**Next** Check perceived dynamics across quiet and compressed tracks before publishing.

## 2026-12-30 23:05 — Codex
Restored pre-boost bar heights. Exceptional pre-gain peaks briefly increase reach only on rising bands. Steady and Eclipse use phrase contour for subtle release. See GUIDE.md for research. Installed dist/phrase locally with Rust and Blood on 1.8.0. No release.
- 93 tests passed. Compared 100 Steady/Eclipse frames without extra accents with 3499d2a and matched exactly. Replayed 15 s of soundtrack plus synthetic sustained and repeated loud entries. Installed CLI passed all views and Auto.
**Next** Check perceived phrasing in Steady before tuning further.

## 2026-12-31 03:45 — Codex
Installed dist/tension on the local 1.8.0 line. Added causal musical tension and release estimates in kodama_viz/phrasing.py and integrated Steady, Auto, moving scenes and both render paths. See GUIDE.md for cues, limitations and research. No new release.
- 98 tests passed including equal-level harmonic departure/return, silence, noise rejection and renderer parity. Verified installed Rust and Blood libraries plus all 12 CLI views and Auto. Phrase analysis averaged 0.12 ms per 10 ms hop on 15 s of launch audio (99th percentile 0.84 ms).
**Next** Check perceived phrasing on varied live mixes before further tuning.

## 2026-12-31 04:01 — Codex
Installed dist/steady locally on the 1.8.0 line. New Rust Steady Sixel path in kodama_viz/native/steady.rs shares live bar heights with the ANSI renderer. Added a 230 ms reflection, note crest sparks and a more vivid Steady palette. See GUIDE.md for text fallback. No new release.
- 102 tests passed, including frame dimensions, crest decay and independent reflection history. Verified installed CLI switches between all views, and both normal and fullscreen detection in private Foot. Median build 1.02 ms and terminal response 1.04 ms over 50 redraws at 93×41.
- Local preview at ~/.codex/visualizations/2026/12/21/01a29906-4ea8-7e51-8652-b21d22d9d1fa/Steady-Foot.mp4 (240 real Foot captures with launch audio).
**Next** Check the feel of the reflection with mixed music and larger terminals before a release.

## 2026-12-31 04:12 — Codex
Restored Steady on 5, moved the pixel view to Prism on v, and smoothed continuous velocity separately from beat timing. Added direct Soloist capture, local playback clock and section maps for repeat listens in kodama_viz/soloist.py. See GUIDE.md for first-listen limits. Installed dist/soloist locally with source auto and native Rust and Blood on 1.8.0. No new release.
- 107 tests passed. Compared 140 fixed-input Steady frames with 7e62151, all matched. On a 20 s launch soundtrack replay, 31 detected hits kept their timestamps and step-to-step speed variation fell 56–81% across five motion clocks. Verified installed CLI switches between 13 views and Auto and connects to paused Soloist, with desktop fallback.
**Next** Check perceived transitions across first and repeat plays of a varied track before tagging.

## 2026-12-31 04:18 — Codex
Added stereo lighting to Steady, Eclipse, Dusk and Prism with the existing left/right FFT data. Steady is Mateo's favorite in README.md. Installed dist/spatial locally with Rust and Blood. No release.
- 40 focused tests passed. A 20 s soundtrack replay matched all 2,000 prior samples for bar heights, motion clocks and hit timing. Verified installed CLI with 13 views and Auto.
**Next** Check the strength of the lighting on hard-panned recordings before adjusting the visual contrast.

## 2026-12-31 04:29 — Codex
Lowered Steady's resting height per frequency in kodama_viz/music.py and applied it only to Steady in viz.py. Installed dist/steady-contrast on 1.8.0 with native Rust and Blood. No release.
- Replayed a 142 s stereo recording. Across seconds 5–138, mean bar height fell 23%, and mean center-bar range in 600 ms windows increased 31%. Same beat timestamps. Renderer, engine, response and visual tests passed, including two new contrast cases. Checked all 13 views and Auto in the installed CLI.
**Next** Check perceived contrast on quieter arrangements before extending the adjustment to other views.
