# OtoWave

OtoWave combines the Japanese word for sound, *oto* (音), with the English word *wave*. It turns live Spotifast audio into six terminal visualizations.

Play a track on this computer in Spotifast and run `otowave` or `./viz.py` in a UTF-8 truecolor terminal. The controls start visible. Press **h** to hide them or bring them back. The **h** hint always stays in the bottom right. Spotifast itself stays unchanged.

| Key | Action |
| --- | --- |
| 1–6 | Select Eclipse, Halo, Stereo, Dusk, Steady or Saturn |
| h or ? | Show or hide the shortcut line |
| m | Cycle all six views |
| s | Reset timing to automatic |
| c | Cycle violet, mint and amber |
| [ / ] | Advance / delay the picture in 10 ms steps |
| Space | Play or pause |
| p / n | Previous or next song |
| q / Esc | Quit |

All views adapt automatically to local audio. The analyzer compares current intensity with a rolling baseline, measures changes in 72 spectral bands and tracks stereo width and balance. Repeated bass attacks establish a pulse interval. The estimate fades during breaks, and a held note does not trigger a new beat every frame. This measures the mixed audio and does not identify individual instruments or use track genre labels.

- **1 Eclipse** puts bass in the middle and treble at the edges. Fresh attacks brighten individual bands. The white waveform traces the latest 16 ms.
- **2 Halo** changes the shape and speed of its rim with brightness and rhythm. Bass attacks send waves outward and treble lights the sparks.
- **3 Stereo** plots channel difference horizontally and sum vertically. The trace brightness and fade follow stereo width.
- **4 Dusk** softens peaks over a longer interval during sustained passages. The reflection responds to the overall intensity.
- **5 Steady** keeps Eclipse’s spectral heights, softens the white waveform and colours sustained notes more gradually.
- **6 Saturn** blends a drifting ellipse and a figure eight as the rhythm settles. Kicks give it a springy bounce. Louder sections bring it closer, stereo balance shifts its position and bright passages open the rings. The clouds, rings and moon move at different speeds.

The bottom bar shows elapsed time and duration in every view.

Launch directly with `otowave --mode saturn`, `otowave --mode steady`, `otowave --mode halo`, `--mode stereo`, `--mode dusk` or `--mode eclipse`.

## Timing

Sync is always active. AUTO shows the calculated delay. TRIM shows an adjustment relative to automatic timing. Press s to clear it. A delay of 0 ms means the current audio is shown immediately.

The companion monitors Spotifast's local output via PipeWire-Pulse, preferring the Soloist output. Audio stays in memory. Remote Spotify Connect playback has no local signal. Track information comes from Spotifast's CLI, independently of audio timing.

At up to 60 frames per second, the analyzer reads the newest 2,048 stereo frames at 48 kHz, applies a Hann window and combines left and right FFT power across 72 bands. Peaks rise immediately and decay over several frames. The display queue uses the active Bluetooth transport delay when available, minus an estimated 35 ms for analysis and display. The header shows the added delay. Device reporting, terminal rendering and buffering vary. If the visuals arrive early, press ] or start with `otowave --offset 30` to add 30 ms. If late, press [ or use a negative offset. The minimum added delay is zero.

## Requirements

Linux with Python 3, FFTW single precision, pactl and parec (libpulse), Spotifast with now-playing --raw, and optionally busctl for BlueZ. Run `python -m unittest -v` here to test without audio hardware. To install the command and launcher for your user, run these commands from the project directory.

```sh
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications"
ln -s "$PWD/viz.py" "$HOME/.local/bin/otowave"
sed "s|^Exec=.*|Exec=$HOME/.local/bin/otowave|" otowave.desktop > "$HOME/.local/share/applications/otowave.desktop"
```

Keep this directory in place and make sure `~/.local/bin` is on your PATH.
