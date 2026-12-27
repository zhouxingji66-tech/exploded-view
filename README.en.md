# Exploded View

**Turn a product name and model number into an editable 3D line animation.**　[中文](README.md)

[![Silent 45-second preview featuring headphones, a controller, a four-cylinder engine, a running shoe and a mechanical watch.](examples/film-45s.webp)](https://github.com/zhouxingji66-tech/exploded-view/raw/refs/tags/v1.2.0/examples/exploded-view-45s.mp4)

**[Download the 45-second film with sound](https://github.com/zhouxingji66-tech/exploded-view/raw/refs/tags/v1.2.0/examples/exploded-view-45s.mp4)** · [Download the 1080p master](https://github.com/zhouxingji66-tech/exploded-view/releases/download/v1.2.0/exploded-view-45s-1080p.mp4) · [Get the latest skill](https://github.com/zhouxingji66-tech/exploded-view/releases/latest/download/exploded-view.zip)

Follow a voice coil, a crankshaft and a watch gear as five products come apart. The promotional film uses conceptual models with English narration and Chinese subtitles. The skill ships with the headphone example.

## Set the pace

| Duration | Motion |
| --- | --- |
| 30 seconds | Full speed for a quick overview |
| 45 seconds | Two-thirds speed to follow each assembly |
| 60 seconds | Half speed for reading the callouts |

Pick Chinese or English names and functions. The callouts track the moving parts. All three settings keep the camera, labels and sound effects in sync at 1920 × 1080 and 60 fps.

## Inside a pair of headphones

[![The headband lifts as the ear pads, drivers and grilles separate and slide back into place.](examples/headphones.gif)](examples/headphones.mp4)

[Watch the original 30-second headphone demo](examples/headphones.mp4) · [Download the original 1080p60 example](https://github.com/zhouxingji66-tech/exploded-view/releases/download/v1.1.0/headphones-1080p60.mp4)

The camera sweeps past the grille and slows as the ear pads pull away from the drivers. It swings around the other side as all 54 groups snap back into place.

This Agent Skill guides a coding agent through modeling a product from references and turning its parts into an animated exploded view. The result is a single editable `film.py` that generates the geometry, fine outlines, tracking labels, camera moves and stereo sound.

## Make a film about your object

Extract the skill ZIP into your project's `.agents/skills/` directory. Check that `.agents/skills/exploded-view/SKILL.md` exists. Reopen the project in a compatible agent, enter the product name and model, and optionally attach references.

> Use $exploded-view to take apart the Sony WH-1000XM4 over-ear headphones. Make it 45 seconds long with English labels.

With network access, the agent checks manufacturer documentation and teardown sources for the exact model before building the parts. The included [iFixit lookup](skills/exploded-view/scripts/research.py) finds repair guides. For this model the [left board](https://www.ifixit.com/Guide/Sony+WH-1000XM4+Motherboard+Replacement/167572) and [right touch cable](https://www.ifixit.com/Guide/Sony+WH-1000XM4+Touch+Sensor+Replacement/167571) require different layouts. The standalone film renders offline and documents inferences in source comments.

**The video above illustrates generic dynamic headphones, including conceptual driver layers. The Sony model is a separate research example.**

Alternatively, use a version of the GitHub CLI that supports `gh skill`.

```bash
gh skill install zhouxingji66-tech/exploded-view exploded-view
```

A single photo shows the outside. The agent will infer hidden parts for a conceptual illustration. Include teardown images, drawings or separate 3D parts when layout and dimensions matter. The headphone model is a conceptual motion study.

## Render the headphone demo

From the root of the downloaded repository, run the self-contained headphone example with [uv](https://docs.astral.sh/uv/).

```bash
uv run skills/exploded-view/assets/film.py --duration 45 --lang en --credit ""
```

This creates `film-1080p-45s-en.mp4` next to the script. Use `--duration 30`, `45` or `60` and `--lang zh` or `en`. Choose a closing credit with `--credit "Your name"` or pass an empty string to skip it. An interactive terminal prompts for missing options. The defaults are 30 seconds, Chinese labels and no credit. Chinese text requires a system font such as Noto Sans CJK SC.

Use Python 3.10–3.14 with OpenGL 3.3 and system fonts. Headless Linux requires EGL. uv installs the dependencies declared in the script. With pip, run `python -m pip install numpy moderngl skia-python scipy imageio-ffmpeg` before launching the script with Python.

For an 18-frame contact sheet and assembly and timing checks, run this in an environment with the dependencies installed.

```bash
python skills/exploded-view/scripts/check.py skills/exploded-view/assets/film.py frames.png
```

[Modeling guide](skills/exploded-view/SKILL.md) · [Sample source](skills/exploded-view/assets/film.py)
