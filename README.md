<p align="center">
  <img src="docs/kodama.png" width="100%" alt="Kodama — a moonlit lake, a pine forest and a glowing waveform">
</p>

<p align="center">
  <strong>こだま &nbsp;·&nbsp; A live terminal visualizer for Spotifast</strong><br>
  Six ways to watch a song move, from a quiet reflection to a planet dancing on its rings.
</p>

<p align="center">
  <a href="#gallery">Gallery</a> &nbsp; / &nbsp;
  <a href="#quick-start">Quick start</a> &nbsp; / &nbsp;
  <a href="#controls">Controls</a> &nbsp; / &nbsp;
  <a href="#sync">Sync</a>
</p>

## Gallery

Each preview uses the same four seconds of synthesized stereo audio. Watch the kick lift the center of Eclipse, send a ripple through Halo, and nudge Saturn out of orbit.

<table>
<tr>
<td width="50%" valign="top">

**01 &nbsp; Eclipse** &nbsp; · &nbsp; <kbd>1</kbd>

<img src="docs/eclipse.gif" width="100%" alt="A white waveform crosses a mirrored violet and coral spectrum">

Bass rises in the middle. Treble lights the edges. The white trace shows the latest 16 milliseconds of audio.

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

<img src="docs/steady.gif" width="100%" alt="A warm red spectrum moves beneath a gently undulating white trace">

The spectrum moves just as far as Eclipse. Only the white trace stays close to the center.

</td>
<td width="50%" valign="top">

**06 &nbsp; Saturn** &nbsp; · &nbsp; <kbd>6</kbd>

<img src="docs/saturn.gif" width="100%" alt="A striped golden planet bobs inside tilted rings against a field of stars">

A steady rhythm bends the orbit into a figure eight. The clouds, rings, and moon each move at their own speed.

</td>
</tr>
</table>

## Quick start

Kodama runs alongside [Spotifast](https://spotifast.rocks) on Linux. Play a song **on this computer** and open a UTF-8 truecolor terminal. A dark background and at least 30 rows give Halo and Saturn room to move.

You'll need Python 3, single-precision FFTW, PulseAudio or PipeWire-Pulse with `pactl` and `parec`, and a Spotifast version that supports `now-playing --raw`. Bluetooth delay detection also uses `busctl` and BlueZ.

```sh
git clone https://github.com/Mateooo93/kodama.git
cd kodama
./viz.py --mode saturn
```

Press **m** to explore the views, **c** to change colors, or **h** to tuck away the controls.

<details>
<summary><strong>Install the kodama command and desktop launcher</strong></summary>

Run these from the cloned directory. Keep it in place because the command links to the source.

```sh
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications"
ln -s "$PWD/viz.py" "$HOME/.local/bin/kodama"
sed "s|^Exec=.*|Exec=$HOME/.local/bin/kodama|" kodama.desktop > "$HOME/.local/share/applications/kodama.desktop"
```

With `~/.local/bin` on your PATH, run `kodama` for Eclipse or choose a starting view with `kodama --mode halo`. The available names are `eclipse`, `halo`, `stereo`, `dusk`, `steady`, and `saturn`.

</details>

## Controls

| Key | Action |
| --- | --- |
| <kbd>1</kbd> – <kbd>6</kbd> | Jump to a view in gallery order |
| <kbd>m</kbd> | Cycle through views |
| <kbd>c</kbd> | Switch between violet, mint, and amber |
| <kbd>h</kbd> or <kbd>?</kbd> | Toggle controls. The **h** hint stays visible |
| <kbd>Space</kbd> | Play or pause |
| <kbd>p</kbd> / <kbd>n</kbd> | Previous or next track |
| <kbd>[</kbd> / <kbd>]</kbd> | Show visuals 10 ms earlier or later |
| <kbd>s</kbd> | Restore automatic timing |
| <kbd>q</kbd> or <kbd>Esc</kbd> | Quit Kodama and leave playback alone |

## Sync

**AUTO** is on from the start. The number in the header is the extra display delay. If the picture arrives before the beat, press <kbd>]</kbd>. If it trails the beat, press <kbd>[</kbd>. You can also start with a signed adjustment such as `kodama --offset 30`.

<details>
<summary><strong>How Kodama listens</strong></summary>

Kodama monitors Spotifast’s local output, preferring its Soloist stream. Audio stays in memory. Playback on a different Spotify Connect device leaves no local signal to visualize.

At up to 60 frames per second, Kodama analyzes 2,048 stereo samples per channel at 48 kHz. A Hann window and two FFTs feed 72 frequency bands. The analyzer tracks changes in each band, stereo width, recurring bass hits, and the loudness of a passage relative to the preceding few seconds.

Where available, Kodama uses the Bluetooth transport’s reported delay, allowing about 35 ms for analysis and display. Hardware and terminal buffering vary. A reading of 0 ms means Kodama displays the current audio immediately.

Run `python -m unittest -v` from the project directory to check the analyzer, rendering, timing, and controls without playing audio.

</details>
