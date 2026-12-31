# Kodama guide

[Quick start](README.md#quick-start) · [Install](#linux-requirements) · [Sources](#audio-sources) · [Configuration](#configuration) · [Controls](#controls) · [Sync](#sync) · [Gallery](#gallery)

Saved Flux and Sakura selections now open Vortex and Phoenix. Press `7` or `0` to try them, or `u` for Auto.

## Linux requirements

Use Python 3.11 or newer and a running PulseAudio or PipeWire-Pulse server. If you need pipx, single-precision FFTW, or the `pactl` and `parec` audio tools, install the packages for your distribution before following the [quick start](README.md#quick-start).

| Distribution | Install prerequisites |
| --- | --- |
| Arch Linux | `sudo pacman -S --needed python python-pipx fftw libpulse` |
| Debian / Ubuntu | `sudo apt install python3 pipx libfftw3-single3 pulseaudio-utils` |

If your shell cannot find `kodama` after installation, run `pipx ensurepath` and open a new terminal. If you used the old manual setup, move the old `~/.local/bin/kodama` shortcut aside first. Your config stays in place.

<details>
<summary><strong>Install with uv or pip instead</strong></summary>

With **uv**, install an isolated command on your PATH.

```sh
uv tool install https://github.com/Mateooo93/kodama/releases/download/v1.8.0/kodama_viz-1.8.0-py3-none-any.whl
```

If needed, run `uv tool update-shell` and reopen the terminal.

With **pip**, use an active virtual environment. The command is available while that environment is active.

```sh
python -m pip install https://github.com/Mateooo93/kodama/releases/download/v1.8.0/kodama_viz-1.8.0-py3-none-any.whl
```

To install a local checkout, run `pipx install .` from its root. To try it without installing, run `uv run kodama`.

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

Start playback, then run `kodama --list-sources`. It prints the default output, available devices, app names, stream IDs and media players. Use the names from your machine. If you haven't installed the command yet, substitute `uv run kodama` for `kodama`.

| Listen to | Command |
| --- | --- |
| Everything on the default output | `kodama` |
| One app, even if its stream restarts | `kodama --source app:firefox` |
| A name containing spaces | `kodama --source "app:Google Chrome"` |
| One current stream, such as a browser tab | `kodama --source stream:123` |
| One output by name or ID | `kodama --source sink:42` |
| Soloist when playing, otherwise desktop audio | `kodama --source auto` |
| Only the Soloist stream | `kodama --source soloist` |
| Spotifast with its native controls as a fallback | `kodama --source spotifast` |

**Desktop** follows the default output as you switch devices. It includes notification sounds and other apps on that output. **App** matches an exact name without regard to case. If an app has several streams, Kodama picks the highest active stream ID. Use a stream ID to target a specific one. IDs can change after restarting an app or reconnecting a device. For a permanent setting, prefer an app or output name.

### Soloist and repeat listens

In the development version, set `source = "auto"` and leave `player = "auto"` to prefer Soloist when it plays. Look for **SOLOIST** beside the playback status. Kodama reads the running player’s [local playback clock](https://developer.spotify.com/personal/documentation/soloist/reference/soloist-ctl) and monitors its own audio stream. It also recognizes Soloist running inside Spotifast.

Soloist provides the track length and playhead. The first listen follows live audio. Kodama saves one energy estimate every half second under `~/.cache/kodama/phrases/` (or `$XDG_CACHE_HOME/kodama/phrases/`). The filenames use hashed track IDs. The files contain no sound, titles or artist names. Close Kodama and delete that directory to forget the maps. Use `--source desktop` to skip this feature.

On replay, Kodama compares each passage with the rest of the recorded song and looks about a second ahead for changes. Camera speed and Steady’s colors can ease into a chorus. Auto waits for the music to change before switching. Skipped passages stay uncharted until played.

### Track information and playback keys

Audio capture and media controls work independently. Kodama can visualize games and other apps that don't publish track information. The title, progress indicator and playback keys need a supported player.

With `player = "auto"`, desktop mode uses a single playing MPRIS player. With multiple playing players, choose one explicitly. App mode looks for a matching MPRIS name. Device and stream selections leave controls off unless you choose a player. Spotifast mode tries Soloist first and falls back to the Spotifast CLI.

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
cinematic = false
offset = 0
controls = true
```

- **mode** chooses `auto`, `eclipse`, `halo`, `stereo`, `dusk`, `steady`, `saturn`, `vortex`, `singularity`, `rush`, `phoenix`, `nebula`, `rain`, or `prism`.

Press **o** during playback to preview and save the view, colors, sync offset, controls and cinema mode. Choices are remembered per configuration profile without rewriting TOML. Changing a default in the file supersedes its saved value. Command-line options take priority.

- **palette** sets a color filter. Use `natural` for each scene’s original colors, or tint them with `violet`, `mint` or `amber`. For fixed colors use `classic-violet`, `classic-mint` or `classic-amber`.
- **cinematic** fills the terminal with just the visualization. Press `f` again to restore the previous interface. Try `kodama --cinematic`. Cinema defaults to off.
- **offset** adjusts automatic timing by −750 to +750 milliseconds.
- **controls** hides the shortcut row when set to `false`. **q quit** and **h show controls** stay visible.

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
| <kbd>0</kbd> / <kbd>-</kbd> / <kbd>=</kbd> | Phoenix / Nebula / Rain |
| <kbd>v</kbd> | Prism |
| <kbd>o</kbd> | Open settings. ↑ ↓ select, ← → preview, Enter saves, Esc cancels |
| <kbd>Tab</kbd> in Settings | Switch between settings and shortcuts for visuals, colors, cinema and music playback |
| <kbd>u</kbd> | Toggle Auto or stay on the current view |
| <kbd>m</kbd> | Cycle through views manually |
| <kbd>f</kbd> | Toggle cinematic mode |
| <kbd>c</kbd> | Change tint or Classic palette |
| <kbd>h</kbd> or <kbd>?</kbd> | Toggle controls. **q quit** and **h show controls** stay visible |
| <kbd>Space</kbd> | Play or pause |
| <kbd>p</kbd> / <kbd>n</kbd> | Previous or next track |
| <kbd>q</kbd> or <kbd>Esc</kbd> | Quit Kodama and leave playback alone |

## Sync

Timing is automatic. Press **o**, select **Sync offset**, and use **←** for earlier visuals or **→** for later visuals in 10 ms steps. Press **s** on that row to reset to Auto. Press **Enter** to save.

<details>
<summary><strong>How Kodama listens</strong></summary>

Kodama reads playback monitors or individual playback streams. Audio stays in memory. Only local audio routed through PulseAudio or PipeWire-Pulse is available. Remote playback and apps bypassing that server leave no signal for Kodama to visualize.

Before gain and beat detection, a stereo filter passes 32 Hz through 17.5 kHz and strongly attenuates frequencies at or below 20 Hz and at or above 20 kHz. A quiet-signal gate keeps the visual gain from amplifying near-silence. This approximates audibility from the digital signal. Your listening volume, speakers and hearing range can differ.

Kodama checks the audio every 10 ms, even when several checks fall between redraws. A 1,024-sample window catches bright ticks, snare-like attacks and the leading edge of a bass note. A 2,048-sample window confirms kicks and follows pitch. An expected beat alone never triggers an impact. The display has its own smoother 72-band spectrum. Three ideas guide how those signals move the picture.

- **Pulse and accents.** In [a tapping study](https://pubmed.ncbi.nlm.nih.gov/24982142/), listeners followed timing changes in the lower of two simultaneous tones more closely. Kodama gives bass attacks more influence over the camera pulse. It [compares intervals between attacks](https://webspace.eecs.qmul.ac.uk/s.e.dixon/pub/2001/jnmr.pdf) to estimate tempo. Faster subdivisions can still send individual waves across the screen.
- **Sustained melody.** Inspired by [SuperFlux](https://www.cp.jku.at/research/papers/Boeck_Widmer_DAFx_2013.pdf), the detector compares nearby frequency peaks so vibrato produces fewer false attacks. [Harmonics and pitch continuity](https://mtg.upf.edu/system/files/publications/SalamonGomezMelodyTASLP2012.pdf) help it follow a prominent tone. A high note adds height for as long as it lasts, easing toward the top. A short breath preserves the climb. The detector can follow an instrument as easily as a voice.
- **Auto.** Drawing on [musical boundary perception](https://journals.sagepub.com/doi/abs/10.1177/10298649100140s107) and [section contrast](https://www.audiolabs-erlangen.de/resources/MIR/FMP/C4/C4S4_NoveltySegmentation.html), Auto compares the current sound with the last few seconds and the sound at the last switch. It waits for persistent changes and favors a beat for the handoff. A strong bass return can trigger a faster transition. Press **u** to stay on the current view.

These are live estimates. A bass instrument can sound like a kick, and overlapping instruments can hide a melody. Audio capture, device buffering and terminal rendering all affect the timing you see.

Where available, Kodama uses the Bluetooth transport’s reported delay, allowing about 35 ms for analysis and display. Hardware and terminal buffering vary. At 0 ms, Kodama draws the latest available audio without adding a delay. A negative offset can only reduce an existing delay.

For a source checkout, run `uv run python -m unittest -v` with NumPy and SciPy supplied by the project to check the analyzer, rendering, timing, and controls without playing audio.

</details>

### Motion, Steady and Prism

Steady aligns the white trace with recent audio before smoothing it. Held tones stay visible even when successive samples start at different points in the wave. In narrow windows, Steady and Eclipse preserve the strongest frequency in each bar. Camera movement eases between beats. Sustained notes get longer glides and fast percussion gets shorter ones. Attacks use the latest signal.

With the Rust renderer in a direct Foot session, Prism draws pixel-smooth tips and a thin white trace. The top bars show the current spectrum. Deeper ripples in the reflection show progressively older sound, up to 230 ms back. A few sparks lift off when a rapidly rising note starts to fall. Run `KODAMA_SIXEL=0 kodama --mode prism` for text bars.

The detailed view uses Sixel with cells 5–11 pixels wide and 10–25 pixels tall. It falls back to text when the visual area is smaller than eight rows or larger than 16,000 cells, when the native renderer is unavailable, or during menu changes and Auto transitions.

In Steady, Eclipse, Dusk and Prism, light follows the stereo mix. A guitar on the left can brighten its bars on that side while a cymbal lights up the right. Centered sounds light both sides equally. This leaves bar heights, the white trace and playback volume unchanged.

Steady lets each frequency settle lower over roughly half a second. Fresh notes and strong peaks keep their reach, so there’s more room for the next hit. Steady and Eclipse give a rising bar a little extra reach when a sound stands out above recent peaks. During a build or a soaring note, falling bars linger slightly longer. The white waveform keeps its own timing.

### Musical tension and release

Kodama compares the current notes with roughly six seconds of recent harmony. It also tracks where the melody sits relative to earlier notes, how quickly new sounds arrive, and whether the arrangement is building. The same chord can feel different after a departure. These cues are estimates, especially with dense mixes or music outside twelve-tone tuning.

In Steady, tension brings out the upper bars’ colors. As the phrase settles, the reflection brightens briefly and falling bars linger. Held bars keep their normal height. The moving scenes gather speed and ease back without changing beat timing. Auto lets a resolution finish before switching, unless a strong bass return calls for a cut. A short pause preserves harmonic context, and a longer silence clears it.

The design draws on [Farbood’s work on musical tension](https://alumni.media.mit.edu/~mary/tension.html), [research on chord sequences](https://pubmed.ncbi.nlm.nih.gov/8668513/), and studies of [musical expression](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2013.00487/full) and [tension across phrases](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2013.00998/full). Kodama uses changes in the music as cues and makes no assumption about how a listener feels.

### Optional Rust renderer

Rust draws the bars, reflection, waveform and terminal colors in Steady, Prism and Eclipse. It also converts the dot grids in Vortex, Singularity, Rush, Phoenix, Nebula and Rain to colored terminal rows. The Python renderer remains available when the native library is missing.

With a recent stable Rust compiler installed, run this once for a uv tool installation, then restart Kodama.

```sh
"$(uv tool dir)/kodama-viz/bin/python" -m kodama_viz.renderer
```

For other installations, use `python -m kodama_viz.renderer` in Kodama’s Python environment. The build uses only the Rust standard library. Rebuild when the renderer source changes.

### Optional Blood audio engine

Kodama ships with a NumPy implementation. To compile the same spectrum and trace calculations locally, install [Blood](https://github.com/anomalyco/blood) and Clang. Run this with the Python interpreter from your Kodama environment, then restart Kodama.

```sh
python -m kodama_viz.response
```

For a uv tool installation, use `"$(uv tool dir)/kodama-viz/bin/python" -m kodama_viz.response`. Tested with Blood 0.0.28 on Linux x86-64. The library lives under `~/.local/lib/kodama/`. If the Blood source changes, Kodama uses NumPy until you rebuild.

## Dot visibility

In a direct Foot session with small character cells, Kodama draws the dots in Halo, Vortex, Singularity, Rush, Phoenix, Nebula and Rain using transparent Sixel graphics. Each dot occupies a 2×2 pixel square. Extra points fill in curves and trails without changing audio timing. Menus and mixed text transitions use regular characters.

For the original text rendering, run `KODAMA_SIXEL=0 kodama`. Other terminals default to text. To try these dots in another Sixel-capable terminal that reports cell dimensions, run `KODAMA_SIXEL=1 kodama`.

## Gallery

### Pick your colors

Press **o**, move down to **Color style**, then use **← →** to preview a look. Press **Enter** to save or **Esc** to cancel.

| Color style | What you see | Next row |
| --- | --- | --- |
| Natural | Each view has its own mix of colors | Tint · choose None for the original mix |
| Classic | The original look from the first six GIFs | Palette · Violet, Mint or Amber |

Press **c** to change the tint or palette without switching styles.

Here’s Eclipse in **Natural**, with a different hue across the spectrum. Try `kodama --mode eclipse --palette natural`.

<img src="docs/natural.gif" width="640" alt="Eclipse in Natural with teal, blue and violet bars under a white waveform">

Each preview follows the same four seconds of “Moonlit Lake” from the [launch film](https://mateooo93.github.io/kodama/film.mp4), starting at the drop. Watch the kick lift the center of Eclipse, send a ripple through Halo, and nudge Saturn out of orbit.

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

**07 &nbsp; Vortex** &nbsp; · &nbsp; <kbd>7</kbd>

<img src="docs/vortex.gif" width="100%" alt="Luminous strands orbit a wandering core">

Four strands follow different frequency ranges. The core roams across the screen, climbing while a high note holds. Drum hits spread the strands without interrupting the climb. Try `kodama --mode vortex --cinematic`.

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

**10 &nbsp; Phoenix** &nbsp; · &nbsp; <kbd>0</kbd>

<img src="docs/phoenix.gif" width="100%" alt="A firebird with sweeping wings and long trails of sparks">

A firebird banks with the stereo mix. Kicks ripple through its feathers, treble scatters embers and a sustained high note lifts it into the air.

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


**13 &nbsp; Prism** &nbsp; · &nbsp; <kbd>v</kbd>

Watch notes crest above the white line as their reflections ripple down through the previous quarter second. In text mode, a moving pattern of dashes marks the reflection.
