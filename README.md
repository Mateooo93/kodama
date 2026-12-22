<p align="center">
  <img src="docs/kodama.png" width="100%" alt="Kodama — a moonlit lake, a pine forest and a glowing waveform">
</p>

<p align="center">
  <strong>こだま &nbsp;·&nbsp; A live audio visualizer for the Linux terminal</strong><br>
  Twelve ways to watch a song move, from a moonlit lake to a spinning galaxy.
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-97dfbd?style=flat-square"></a>
  <img alt="Linux" src="https://img.shields.io/badge/Linux-24213f?style=flat-square">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-b699fa?style=flat-square">
  <img alt="PipeWire-Pulse" src="https://img.shields.io/badge/PipeWire--Pulse-79e3cb?style=flat-square">
  <img alt="PulseAudio" src="https://img.shields.io/badge/PulseAudio-ffac94?style=flat-square">
  <img alt="Configurable via TOML" src="https://img.shields.io/badge/config-TOML-eac586?style=flat-square">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> &nbsp; / &nbsp;
  <a href="#gallery">Gallery</a> &nbsp; / &nbsp;
  <a href="#audio-sources">Sources</a> &nbsp; / &nbsp;
  <a href="#configuration">Config</a> &nbsp; / &nbsp;
  <a href="#controls">Controls</a> &nbsp; / &nbsp;
  <a href="#sync">Sync</a> &nbsp; / &nbsp;
  <a href="#contributing">Contributing</a> &nbsp; / &nbsp;
  <a href="#license">License</a>
</p>

## Quick start

With [Linux prerequisites](#linux-requirements) installed, use **pipx** once. After that, type **`kodama`** in any terminal.

```sh
pipx install https://github.com/Mateooo93/kodama/releases/download/v1.1.0/kodama_viz-1.1.0-py3-none-any.whl
kodama
```

Play audio from any app on the default output. Press **m** to explore the views, **o** to choose colors, or **h** to hide the controls. Try `kodama --mode saturn` in a dark truecolor terminal with at least 30 rows.

### Let the music pick the view

```sh
kodama --mode auto --cinematic
```

Press **u** to turn Auto on during playback. It listens for sustained changes in rhythm, bass, brightness and stereo width. A vocal passage can fade into Sakura, a build into Flux and a drop into Rush. Auto usually holds a scene for several seconds and can switch sooner on a strong drop. Press **u** again to stay on the current scene, or pick any view manually. Kodama remembers the selection when you reopen it.


<p align="center">
  <img src="docs/launch.gif" width="640" alt="Typing kodama at the terminal prompt opens Eclipse with a moving stereo spectrum, a progress bar and keyboard controls.">
</p>

<p align="center">
  <a href="#linux-requirements">Linux requirements</a> &nbsp; / &nbsp;
  <a href="https://github.com/Mateooo93/kodama/releases/latest">Latest release</a>
</p>

## Gallery

### Pick your colors

Press **o**, move down to **Color style**, then use **← →** to preview a look. Press **Enter** to save or **Esc** to cancel.

| Color style | What you see | Next row |
| --- | --- | --- |
| Natural | Each view has its own mix of colors | Tint · choose None for the original mix |
| Classic | The original look from the first six GIFs | Palette · Violet, Mint or Amber |
| Album | Colors from the cover, with Natural as a fallback | Tint · optional |

Press **c** to change the tint or palette without switching styles. Press **a** to switch to album colors and back.

Here’s Eclipse in **Natural**, with a different hue across the spectrum. Try `kodama --mode eclipse --palette natural --no-album-colors`.

<img src="docs/natural.gif" width="640" alt="Eclipse in Natural with teal, blue and violet bars under a white waveform">

Each preview uses the same four seconds of synthesized stereo audio. Watch the kick lift the center of Eclipse, send a ripple through Halo, and nudge Saturn out of orbit.

<table>
<tr>
<td width="50%" valign="top">

**01 &nbsp; Eclipse** &nbsp; · &nbsp; <kbd>1</kbd>

<img src="docs/eclipse.gif" width="100%" alt="A muted waveform crosses a mirrored violet spectrum">

Bass rises in the middle. Treble lights the edges. A white waveform follows the audio. The bar tips fade across adjacent rows as they move.

</td>
<td width="50%" valign="top">

**02 &nbsp; Halo** &nbsp; · &nbsp; <kbd>2</kbd>

<img src="docs/halo.gif" width="100%" alt="A mint ring pulses, with bright arcs circling its rim">

Bass sends ripples outward. Held notes carry light around the rim, and high frequencies scatter sparks.

</td>
</tr>
<tr>
<td width="50%" valign="top">

**03 &nbsp; Stereo** &nbsp; · &nbsp; <kbd>3</kbd>

<img src="docs/stereo.gif" width="100%" alt="An amber cloud of points expands as the left and right channels diverge">

The two channels draw a figure together. A narrow vertical shape means the left and right signals are close.

</td>
<td width="50%" valign="top">

**04 &nbsp; Dusk** &nbsp; · &nbsp; <kbd>4</kbd>

<img src="docs/dusk.gif" width="100%" alt="A dim teal spectrum rises and settles into a soft reflection">

Soft peaks linger through sustained passages. Pick this one for a quiet corner of your desktop.

</td>
</tr>
<tr>
<td width="50%" valign="top">

**05 &nbsp; Steady** &nbsp; · &nbsp; <kbd>5</kbd>

<img src="docs/steady.gif" width="100%" alt="A muted amber spectrum with a thin center trace">

Steady keeps the responsive bars and gives the white waveform a smaller, smoother range of motion.

</td>
<td width="50%" valign="top">

**06 &nbsp; Saturn** &nbsp; · &nbsp; <kbd>6</kbd>

<img src="docs/saturn.gif" width="100%" alt="A striped golden planet bobs inside tilted rings against a field of stars">

A steady rhythm bends the orbit into a figure eight. The clouds, rings, and moon each move at their own speed.

</td>
</tr>
<tr>
<td width="50%" valign="top">

**07 &nbsp; Flux** &nbsp; · &nbsp; <kbd>7</kbd>

<img src="docs/flux.gif" width="100%" alt="Ribbons of spectral light sweep through a curved tunnel">

Fly through six ribbons of light. Bass hits send waves toward you, stereo balance steers the tunnel, and treble lights up passing sparks. Try `kodama --mode flux --cinematic`.

</td>
<td width="50%" valign="top">

**08 &nbsp; Singularity** &nbsp; · &nbsp; <kbd>8</kbd>

<img src="docs/singularity.gif" width="100%" alt="A glowing accretion disk curves around a black hole">

The disk rolls around a moving black hole. Bass swells the shadow and kicks launch twin jets.

</td>
</tr>
<tr>
<td width="50%" valign="top">

**09 &nbsp; Rush** &nbsp; · &nbsp; <kbd>9</kbd>

<img src="docs/rush.gif" width="100%" alt="A banked neon road races through walls of spectral towers">

Cruise on a flatter road during quiet passages. As the music intensifies, the road accelerates, banks and turns more often. Bass hits send gates toward you. Try `kodama --mode rush --cinematic`.

</td>
<td width="50%" valign="top">

**10 &nbsp; Sakura** &nbsp; · &nbsp; <kbd>0</kbd>

<img src="docs/sakura.gif" width="100%" alt="A flowering cherry tree shedding petals">

Stereo balance leans the branches. Each kick releases a handful of petals.

</td>
</tr>
<tr>
<td width="50%" valign="top">

**11 &nbsp; Nebula** &nbsp; · &nbsp; <kbd>-</kbd>

<img src="docs/nebula.gif" width="100%" alt="A tilted spiral galaxy with a luminous core">

Each arm turns around the same core. Bass pushes the stars outward and higher notes brighten the edges.

</td>
<td width="50%" valign="top">

**12 &nbsp; Rain** &nbsp; · &nbsp; <kbd>=</kbd>

<img src="docs/rain.gif" width="100%" alt="Rain and expanding ripples on a moonlit lake">

Small drops leave rings as they land. Listen for the larger ripples that spread in pairs on bass hits.

</td>
</tr>
</table>

## Linux requirements

Use Python 3.11 or newer and a running PulseAudio or PipeWire-Pulse server. If you need pipx, single-precision FFTW, or the `pactl` and `parec` audio tools, install the packages for your distribution before running the command above.

| Distribution | Install prerequisites |
| --- | --- |
| Arch Linux | `sudo pacman -S --needed python python-pipx fftw libpulse` |
| Debian / Ubuntu | `sudo apt install python3 pipx libfftw3-single3 pulseaudio-utils` |

If your shell cannot find `kodama` after installation, run `pipx ensurepath` and open a new terminal. If you used the old manual setup, move the old `~/.local/bin/kodama` shortcut aside first. Your config stays in place.

<details>
<summary><strong>Install with uv or pip instead</strong></summary>

With **uv**, install an isolated command on your PATH.

```sh
uv tool install https://github.com/Mateooo93/kodama/releases/download/v1.1.0/kodama_viz-1.1.0-py3-none-any.whl
```

If needed, run `uv tool update-shell` and reopen the terminal.

With **pip**, use an active virtual environment. The command is available while that environment is active.

```sh
python -m pip install https://github.com/Mateooo93/kodama/releases/download/v1.1.0/kodama_viz-1.1.0-py3-none-any.whl
```

To install a local checkout, run `pipx install .` from its root. To try it without installing, run `./viz.py`.

</details>

<details>
<summary><strong>Update, uninstall, or add a desktop launcher</strong></summary>

Run `kodama --version` to see your version. To update a pinned install, copy the new wheel URL from [Releases](https://github.com/Mateooo93/kodama/releases/latest) and run `pipx install --force URL` or `uv tool install --force URL` with that URL. To remove the command, run `pipx uninstall kodama-viz` or `uv tool uninstall kodama-viz`.

For an optional app menu shortcut, run these commands after installing with pipx or uv.

```sh
mkdir -p "$HOME/.local/share/applications"
printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Name=Kodama' \
  "Exec=$(command -v kodama)" 'Terminal=true' 'Icon=audio-x-generic' \
  'Categories=AudioVideo;Audio;Music;' > "$HOME/.local/share/applications/kodama.desktop"
```

</details>

Optional integrations include `busctl` for MPRIS and Bluetooth timing, BlueZ for headphone delay reporting, and [Spotifast](https://spotifast.rocks) for native Spotifast controls.

## Audio sources

Start playback, then run `kodama --list-sources`. It prints the default output, available devices, app names, stream IDs and media players. Use the names from your machine. If you haven't installed the command yet, substitute `./viz.py` for `kodama`.

| Listen to | Command |
| --- | --- |
| Everything on the default output | `kodama` |
| One app, even if its stream restarts | `kodama --source app:firefox` |
| A name containing spaces | `kodama --source "app:Google Chrome"` |
| One current stream, such as a browser tab | `kodama --source stream:123` |
| One output by name or ID | `kodama --source sink:42` |
| Spotifast with Soloist and native playback controls | `kodama --source spotifast` |

**Desktop** follows the default output as you switch devices. It includes notification sounds and other apps on that output. **App** matches an exact name without regard to case. If an app has several streams, Kodama picks the highest active stream ID. Use a stream ID to target a specific one. IDs can change after restarting an app or reconnecting a device. For a permanent setting, prefer an app or output name.

### Track information and playback keys

Audio capture and media controls work independently. Kodama can visualize games and other apps that don't publish track information. The title, progress indicator and playback keys need a supported player.

With `player = "auto"`, desktop mode uses a single playing MPRIS player. With multiple playing players, choose one explicitly. App mode looks for a matching MPRIS name. Device and stream selections leave controls off unless you choose a player. Spotifast mode uses its native CLI.

```sh
kodama --source desktop --player none
kodama --source app:chrome --player chromium
kodama --source desktop --player spotifast --mode saturn
```

## Configuration

Run `kodama --init-config` to create [the starter file](kodama_viz/config.example.toml) at `~/.config/kodama/config.toml`. Kodama respects `XDG_CONFIG_HOME` and never overwrites an existing file during setup. Edit the file and restart Kodama.

```toml
source = "desktop"
player = "auto"
mode = "saturn"
palette = "mint"
album_colors = true
cinematic = false
offset = 0
controls = true
```

- **mode** chooses `auto`, `eclipse`, `halo`, `stereo`, `dusk`, `steady`, `saturn`, `flux`, `singularity`, `rush`, `sakura`, `nebula`, or `rain`.
Press **o** during playback to preview and save the view, colors, album tint, sync offset, controls and cinema mode. Choices are remembered per configuration profile without rewriting TOML. Changing a default in the file supersedes its saved value. Command-line options take priority.

- **palette** sets a color filter. Use `natural` for each scene’s original colors, or tint them with `violet`, `mint` or `amber`. For fixed colors use `classic-violet`, `classic-mint` or `classic-amber`.
- **album_colors** follows the current cover. Classic palettes take priority over album colors. With this enabled, Kodama reads local artwork or fetches a cover from a supported HTTPS host supplied by Spotifast or MPRIS. Covers are processed in memory. The header shows **ART** when active and **NO ART** when using the fallback palette. Use `--no-album-colors` to disable requests.
- **cinematic** fills the terminal with just the visualization. Press `f` again to restore the previous interface. Try `kodama --cinematic --album-colors`. Both settings default to off.
- **offset** adjusts automatic timing by −750 to +750 milliseconds.
- **controls** hides the shortcut row when set to `false`. The **h** hint stays visible.

Kodama remembers the last view you selected with `1`–`9`, `0`, `-`, `=`, `m`, or `--mode`. Run `kodama` to resume it. Each `--config` profile keeps its own selection under `$XDG_STATE_HOME/kodama` (normally `~/.local/state/kodama`). Changing `mode` in your configuration resets the starting view. Other command-line flags apply only to the current session.

<details>
<summary><strong>Copy a setup prompt for your coding agent</strong></summary>

```text
Set up Kodama from https://github.com/Mateooo93/kodama on my Linux desktop.
Check Python 3.11+, libfftw3f.so.3,
pactl, parec and the running PulseAudio or PipeWire-Pulse server.
Install the release wheel with pipx or uv tool using the README.
Verify kodama --version from outside the checkout.
Run kodama --list-sources. Use desktop audio by default, or match the app
I name to a listed source. Prefer persistent names over numeric IDs.
Create the config with kodama --init-config only if it doesn't exist.
Preserve existing preferences. For a new profile use Saturn, mint,
automatic timing and visible controls. Tell me how
to launch Kodama and change sources. Leave audio routing unchanged.
```

</details>

## Controls

| Key | Action |
| --- | --- |
| <kbd>1</kbd> – <kbd>9</kbd> | Jump to a view in gallery order |
| <kbd>0</kbd> / <kbd>-</kbd> / <kbd>=</kbd> | Sakura / Nebula / Rain |
| <kbd>o</kbd> | Open settings. ↑ ↓ select, ← → preview, Enter saves, Esc cancels |
| <kbd>u</kbd> | Toggle Auto or stay on the current view |
| <kbd>m</kbd> | Cycle through views manually |
| <kbd>f</kbd> | Toggle cinematic mode |
| <kbd>a</kbd> | Toggle album colors |
| <kbd>c</kbd> | Change tint or Classic palette |
| <kbd>h</kbd> or <kbd>?</kbd> | Toggle controls. The **h** hint stays visible |
| <kbd>Space</kbd> | Play or pause |
| <kbd>p</kbd> / <kbd>n</kbd> | Previous or next track |
| <kbd>[</kbd> / <kbd>]</kbd> | Show visuals 10 ms earlier or later |
| <kbd>s</kbd> | Restore automatic timing |
| <kbd>q</kbd> or <kbd>Esc</kbd> | Quit Kodama and leave playback alone |

## Sync

Automatic audio timing is on from the start and appears as **SYNC**. The number in the header is the extra display delay. If the picture arrives before the beat, press <kbd>]</kbd>. If it trails the beat, press <kbd>[</kbd>. You can also start with a signed adjustment such as `kodama --offset 30`.

<details>
<summary><strong>How Kodama listens</strong></summary>

Kodama reads playback monitors or individual playback streams. Audio stays in memory. Only local audio routed through PulseAudio or PipeWire-Pulse is available. Remote playback and apps bypassing that server leave no signal for Kodama to visualize.

Before gain and beat detection, a stereo filter passes 32 Hz through 17.5 kHz and strongly attenuates frequencies at or below 20 Hz and at or above 20 kHz. A quiet-signal gate keeps the visual gain from amplifying near-silence. This approximates audibility from the digital signal. Your listening volume, speakers and hearing range can differ.

At up to 60 frames per second, Kodama analyzes 2,048 stereo samples per channel at 48 kHz. A Hann window and two FFTs feed 72 frequency bands. The analyzer tracks changes in each band, stereo width, recurring bass hits, and the loudness of a passage relative to the preceding few seconds.

Kodama compares short loudness averages to spot a gradual build. When the bass disappears for longer than a typical beat, motion slows. A strong return adds a brief accent. Three consistent new beat intervals can reset the tempo estimate. These are live estimates and never shift the audio timeline.

Where available, Kodama uses the Bluetooth transport’s reported delay, allowing about 35 ms for analysis and display. Hardware and terminal buffering vary. A reading of 0 ms means Kodama displays the current audio immediately.

For a source checkout, run `uv run python -m unittest -v` with NumPy, SciPy and Pillow supplied by the project from the project directory to check the analyzer, rendering, timing, and controls without playing audio.

</details>

## Contributing

Have a visualizer idea, a bug report, or a fix? [Open an issue](https://github.com/Mateooo93/kodama/issues/new) or read the [contributing guide](CONTRIBUTING.md) to set up a local checkout, run the tests, and submit a pull request.

## License

Kodama is released under the [MIT License](LICENSE). Copyright © 2026 Mateo.
