# Contributing to Kodama

Bug reports, documentation fixes, and new ways to visualize music are welcome. Small fixes can go straight to a pull request. For a new view or a change to the audio engine, consider [opening an issue](https://github.com/Mateooo93/kodama/issues/new) first so we can talk through the idea.

## Report a bug

Tell us which command you ran, what you expected, and what happened. Include your Linux distribution, terminal, and Python version. For a rendering issue, include the view and terminal size. For an audio issue, mention the source, audio server, and whether you used Bluetooth.

If you share output from `./viz.py --list-sources`, remove personal device names and Bluetooth addresses.

## Run a local checkout

1. [Fork Kodama](https://github.com/Mateooo93/kodama/fork) and clone your fork.
2. Install the dependencies in the [quick start](README.md#quick-start).
3. From the project directory, create a branch and run the tests.

```sh
git switch -c my-change
uv run python -m unittest -v
```

The tests use synthetic signals and simulated playback services, so they run without an active audio server. For a live check, play audio locally and run the following command. It uses the example configuration without changing your personal settings.

```sh
uv run kodama --config kodama_viz/config.example.toml --mode halo
```

To test packaging, run `uv build` and install the wheel from `dist/` in a clean environment. Check `kodama --version` and `kodama --help` from outside the checkout.

## Find your way around

The application lives in `kodama_viz/`. The root `viz.py` is a launcher for source checkouts.

| Area | Files |
| --- | --- |
| Audio capture, FFT, terminal rendering and keys | `viz.py` |
| Output selection, MPRIS and Bluetooth timing | `playback.py` |
| Rhythm, dynamics and animation timing | `music.py` |
| Scene rendering | `halo.py`, `saturn.py`, `kinetic.py`, `scenes.py`, `canvas.py` |
| CLI and configuration defaults | `settings.py`, `config.example.toml` |
| Regression tests | `test_viz.py`, `test_playback.py` |

## Submit a pull request

Keep the change focused and explain how you tested it. Add a regression test for behavior changes where practical. Update the README and example configuration if you change the controls, options, or defaults.

For visual changes, try a small terminal and a large one. Check resizing, silence, and a sustained note. A screenshot or short GIF helps reviewers see the difference. For audio changes, check that selecting an unavailable app waits for it instead of capturing another source.

Run `python3 -m unittest -v` and `git diff --check` before submitting. Push your branch to your fork and open a pull request against `Mateooo93/kodama` on `main`.

Please contribute only material you can share under Kodama’s [MIT License](LICENSE).

## Publish a release

Bump the stable `X.Y.Z` version in `pyproject.toml` and update the matching release links in `README.md`, `GUIDE.md` and `docs/index.html` in the same push to `main`. GitHub Actions tests the package, checks the installed CLI and publishes a GitHub release with the wheel and source archive. Ordinary commits leave the release unchanged.

To retry from the latest commit, open **Actions → Release Kodama → Run workflow** on `main`. Existing tags and published assets are never overwritten.
