# Take a watch apart. See what makes it tick.

**One Python file. A 30-second 3D product film.**　[中文](README.md)

[![The bezel, hands, dial and movement separate along the watch axis and return to their seats.](examples/watch.gif)](examples/watch.mp4)

**[Watch the full demo with sound](examples/watch.mp4)** · [Download the 1080p60 master](https://github.com/zhouxingji66-tech/exploded-view/releases/download/v1.0.0/watch-1080p60.mp4) · [Get the skill](https://github.com/zhouxingji66-tech/exploded-view/releases/download/v1.0.0/exploded-view.zip)

The bezel lifts. The hands hang in space. The camera slows just long enough to reveal the gears behind the dial, then the watch clicks back together.

This Agent Skill guides a coding agent through modeling a product from references and turning its parts into an animated exploded view. The result is a single editable `film.py` that generates the geometry, fine outlines, tracking labels, camera moves and stereo sound.

## Make a film about your object

Extract the skill ZIP into your project's `.agents/skills/` directory. Check that `.agents/skills/exploded-view/SKILL.md` exists. Reopen the project in a compatible agent, attach your reference images and try this prompt.

> Use $exploded-view to take apart this portable SSD. Keep the grooves in its housing. Pull back from the USB-C port to reveal the board and chips. Leave the credit blank and deliver one Python file.

Alternatively, use a version of the GitHub CLI that supports `gh skill`.

```bash
gh skill install zhouxingji66-tech/exploded-view exploded-view
```

A single photo shows the outside. The agent will infer hidden parts for a conceptual illustration. Include teardown images, drawings or separate 3D parts when layout and dimensions matter. The sample watch is a conceptual motion study.

## Render the included watch

From the root of the downloaded repository, run the self-contained watch example with [uv](https://docs.astral.sh/uv/).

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
