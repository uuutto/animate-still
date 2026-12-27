<h1 align="center">Animate Still</h1>

<p align="center">
  Turn a single illustration into a quiet loop with Codex, Python and FFmpeg.<br>
  <a href="./README.md">中文</a> · <a href="https://uuutto.github.io/animate-still/"><strong>Tutorial (中文)</strong></a> · <a href="https://uuutto.github.io/animate-still/downloads/animate-still.zip">Toolkit ZIP</a>
</p>

<a href="https://uuutto.github.io/animate-still/#how">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="./docs/assets/cover.jpg">
    <img src="./docs/assets/harbor-loop.webp" width="100%" alt="Rain falls outside a harbor window, steam rises from the tea, and the person by the window blinks.">
  </picture>
</a>

<p align="center"><sub>Harbor Rain · 10-second loop · <a href="https://uuutto.github.io/animate-still/#how">Compare the original, mask and animation</a></sub></p>

Watch the handle of the teacup. You can see rain through the opening, but the cup itself blocks the streaks. That small gap is a good place to start when learning to mask a scene.

## Animate your own illustration

Attach an image you have permission to use in a Codex session that can view images, write files and run local commands. Try this prompt without installing a skill.

```text
Keep the original intact. Write and run code
to create a silent 8-second loop.
Keep the camera fixed.

Choose one main movement. Mark the moving
and protected areas. Fill in the background
that the motion will reveal. Start each
frame from the same base image.
Preview the result, fix ghosting and
occlusion errors, and check the seam.

Return a 30 fps MP4, a 20 fps looping WebP,
the mask, an editable script and the
commands to run it again.
```

Pick a straight edge near the movement. If the hair moves, does the window frame bend with it? Ask Codex to fix that boundary before adding another effect.

For repeated use, copy the [skill folder](./animate-still/) to `.agents/skills/animate-still/` in your project. Start a new session and invoke `$animate-still`. The [prompt builder](https://uuutto.github.io/animate-still/#prompt) and [skill instructions](./animate-still/SKILL.md) are in Chinese.

**Each new image needs its own masks and motion script.** The sample below uses coordinates specific to Harbor Rain. Hair, rain and reflections work well for subtle loops. Walking or turning around usually requires extra views of the subject.

## Animate long hair and keep the original blink

[Try the long-hair prompt (中文)](https://uuutto.github.io/animate-still/?prompt=hair#prompt) · [Setup and rendering guide (中文)](./animate-still/references/long-hair.md)

Supply the original image and your existing animation script. See-through exports a layered PSD and transparent parts. Mark the roots, tips and occlusions for the new image, then use the Mesh Avatar Studio spring solver to move the long strands. Your script still draws the eyes and bangs. The compositor checks the selected eye region against the original animation on every sampled frame before encoding. You can reuse the layers when you adjust the wind.

> Use `$animate-still` to keep the original blink and bangs. Let the two ponytails sway slightly out of sync. Keep the body, collar and background still. Preview the closed eyes and the extremes of the swing before exporting a silent loop.

This optional workflow needs local See-through weights, a compatible NVIDIA GPU, the Mesh Avatar Studio source and Node.js. The ZIP excludes model weights. The Harbor Rain exercise below runs with the original dependencies.

## Render Harbor Rain locally

[Download and extract the toolkit](https://uuutto.github.io/animate-still/downloads/animate-still.zip) or clone this repository. The sample includes the artwork, mask and renderer. You can run it without Codex.

Use Python 3.10+ with FFmpeg and ffprobe on your PATH. FFmpeg 6+ with libx264 is recommended. From the folder containing `requirements.txt`, activate a virtual environment and run the following commands.

```sh
python -m pip install -r requirements.txt
python harbor/render.py --check
python harbor/render.py --out harbor-loop.mp4
python animate-still/scripts/check_loop.py harbor-loop.mp4 --seconds 10 --fps 30
```

- **Inspect the mask.** Compare `harbor/.check/areas.png` with the [base image](./harbor/harbor.png). Check the gap in the handle. Open `harbor/.check/blink.png` to see the eyelid poses.
- **Watch the loop.** Play `harbor-loop.mp4` twice in a row. The silent clip has 300 frames over 10 seconds. Watch the rain across the seam. The checker flags unusual frame differences, so always review the motion yourself.
- **Change one setting.** Run `python harbor/render.py --rain 0.6 --out harbor-light.mp4` and compare the rain with the original. The renderer refuses to overwrite a video.

<details>
<summary>Export an animated WebP or adjust the steam and blinking</summary>

Use FFmpeg with libwebp to export a 20 fps loop and check it.

```sh
ffmpeg -n -v error -i harbor-loop.mp4 -an -vf "fps=20,scale=720:-2:flags=lanczos" -c:v libwebp -quality 82 -loop 0 harbor-loop.webp
python animate-still/scripts/check_loop.py harbor-loop.webp --seconds 10 --fps 20
```

Pass `--steam 1.2` to the renderer for stronger steam or `--no-blink` to disable blinking. Choose a new output name each time.

</details>

## Three more 8-second loops

Select an image to compare the still and animation in the tutorial. These are compressed previews. Only Harbor Rain includes the full source artwork and renderer.

<p align="center">
  <a href="https://uuutto.github.io/animate-still/?scene=pond"><img src="./docs/assets/pond.webp" width="33%" alt="Lotus pond, staggered hair movement and ripples"></a>
  <a href="https://uuutto.github.io/animate-still/?scene=snow"><img src="./docs/assets/snow.webp" width="33%" alt="Snowy crossing, flakes in front of and behind the subject"></a>
  <a href="https://uuutto.github.io/animate-still/?scene=race"><img src="./docs/assets/race.webp" width="29.3%" alt="Trackside wind, moving flag and stationary flagpole"></a>
</p>

Watch where the ripples meet the lotus stems, how the snow passes behind the subject, and how the flag flutters while its pole stays straight.

<details>
<summary>Offline viewing and tutorial maintenance</summary>

Choose “保存离线教程” at the bottom of the [online tutorial](https://uuutto.github.io/animate-still/) for a self-contained HTML file with the previews and toolkit.

From the repository root, run `python -m http.server 8000 --directory docs` and open `http://localhost:8000/`. After changing the prompt, skill or exercise files, run `python package.py` to refresh the prompt data, mask and toolkit.

</details>

Inspired by [シロナガス’s original post](https://x.com/shironagasu_ai/status/2105793357452829056). Check usage rights before sharing someone else’s artwork or a derivative animation.
