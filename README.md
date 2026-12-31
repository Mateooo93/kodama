<h1 align="center">Kodama &nbsp;こだま</h1>

<p align="center">
  A live audio visualizer for the Linux terminal.<br>
  Pick one of thirteen views or let the music choose.
</p>

<p align="center">
  <a href="https://mateooo93.github.io/kodama/film.mp4">
    <img src="docs/film.jpg" width="720" alt="Watch the Kodama launch film. A pixel sunset over a forest lake.">
  </a>
  <br>
  <a href="https://mateooo93.github.io/kodama/film.mp4"><strong>▶ Watch the launch film · 1:06</strong></a>
  &nbsp; · &nbsp; <a href="https://mateooo93.github.io/kodama/">Explore the gallery</a>
</p>

## Quick start

You’ll need Linux, Python 3.11+, pipx, FFTW and PulseAudio or PipeWire-Pulse. See [install commands for your distro](GUIDE.md#linux-requirements).

```sh
pipx install https://github.com/Mateooo93/kodama/releases/download/v1.8.0/kodama_viz-1.8.0-py3-none-any.whl
kodama
```

Play something in any app. Kodama listens to your default audio output and remembers your last view. To follow the changes in a song with the controls hidden, try `kodama --mode auto --cinematic`.

> My favorite is **Steady**. Press **5** to try it. — Mateo

On the [development version](GUIDE.md#audio-sources), run `kodama --source auto` to follow Soloist when it plays. Press **v** for Prism.

## Controls

| Key | Action |
| --- | --- |
| `m` · `u` | Cycle views · toggle Auto |
| `c` · `f` | Change colors · toggle cinema |
| `o` | Open settings, then press `Tab` for all shortcuts |
| `h` · `q` | Hide or show controls · quit |

To follow just one app, run `kodama --list-sources` and pick its name, for example `kodama --source app:firefox`.

[Gallery](GUIDE.md#gallery) · [Configuration](GUIDE.md#configuration) · [Audio and sync](GUIDE.md#sync) · [Contributing](CONTRIBUTING.md) · [MIT License](LICENSE)
