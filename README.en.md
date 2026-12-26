# Inside a pair of over-ear headphones

**Enter a product and model. Your agent researches its parts and builds a 30-second film in one Python file.**　[中文](README.md)

[![The headband lifts as the ear pads, drivers and grilles separate and slide back into place.](examples/headphones.gif)](examples/headphones.mp4)

**[Watch the full demo with sound](examples/headphones.mp4)** · [Download the 1080p60 master](https://github.com/zhouxingji66-tech/exploded-view/releases/download/v1.1.0/headphones-1080p60.mp4) · [Get the skill](https://github.com/zhouxingji66-tech/exploded-view/releases/download/v1.1.0/exploded-view.zip)

The camera sweeps past the grille and slows as the ear pads pull away from the drivers. It swings around the other side as all 54 groups snap back into place.

This Agent Skill guides a coding agent through modeling a product from references and turning its parts into an animated exploded view. The result is a single editable `film.py` that generates the geometry, fine outlines, tracking labels, camera moves and stereo sound.

## Make a film about your object

Extract the skill ZIP into your project's `.agents/skills/` directory. Check that `.agents/skills/exploded-view/SKILL.md` exists. Reopen the project in a compatible agent, enter the product name and model, and optionally attach references.

> Use $exploded-view to take apart the Sony WH-1000XM4 over-ear headphones.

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
uv run skills/exploded-view/assets/film.py --credit ""
```

The script writes `film-1080p.mp4` next to itself. The 30-second film contains 1,800 frames at 1920 × 1080, 60 fps, with H.264 video and stereo AAC audio. There is no fixed watermark. Pass `--credit "Your name"` for a shutter transition and a 1.5-second hold. Without that option, an interactive terminal prompts you for a credit. Press Enter to skip it.

Use Python 3.10–3.14 with OpenGL 3.3 and system fonts. Headless Linux requires EGL. uv installs the dependencies declared in the script. With pip, run `python -m pip install numpy moderngl skia-python scipy imageio-ffmpeg` before launching the script with Python.

For an 18-frame contact sheet and assembly and timing checks, run this in an environment with the dependencies installed.

```bash
python skills/exploded-view/scripts/check.py skills/exploded-view/assets/film.py frames.png
```

[Modeling guide](skills/exploded-view/SKILL.md) · [Sample source](skills/exploded-view/assets/film.py)
