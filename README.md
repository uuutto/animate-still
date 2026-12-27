<h1 align="center">插画转动图工作流</h1>

<p align="center">
  用 Codex、Python 和 FFmpeg，把单张插画做成局部循环动画。<br>
  <a href="https://uuutto.github.io/animate-still/"><strong>交互教程</strong></a> · <a href="https://uuutto.github.io/animate-still/#prompt">提示词</a> · <a href="https://uuutto.github.io/animate-still/downloads/animate-still.zip">工具包 ZIP</a> · <a href="./README.en.md">English</a>
</p>

<a href="https://uuutto.github.io/animate-still/#how">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="./docs/assets/cover.jpg">
    <img src="./docs/assets/harbor-loop.webp" width="100%" alt="港湾夜雨，窗外落雨，茶杯冒着热气，窗边的人偶尔眨眼。点击查看制作过程。">
  </picture>
</a>

<p align="center"><sub>《港湾夜雨》 · 10 秒循环预览 · <a href="https://uuutto.github.io/animate-still/#how">对照原图、运动范围和成片</a></sub></p>

试着盯住杯柄看一会儿。雨丝穿过杯柄中间的空隙，却不会落到杯身上。做这类循环时，先画准哪些地方要保持静止，再给其余部分加动作。

## 用自己的插画

1. 在能读图、写文件并执行命令的 Codex 会话中打开工作目录，附上你有权使用的插画。
2. 用[提示词生成器](https://uuutto.github.io/animate-still/#prompt)选择场景和时长，或直接复制下面这段。第一次试用无需安装 Skill。
3. 看预览时，找一条本该静止的边线。比如发梢抬起时，后面的窗框有没有跟着弯？

```text
保留原图。请写代码并运行，做一段
8 秒、固定镜头的无声循环动画。

选一个主动作，画出运动区和保护区。
补好移动后露出的背景。
每帧都从同一份底图开始。
先预览，检查遮挡、重影和首尾衔接，
修正后再导出。

交付 MP4（30 fps）、循环 WebP（20 fps）、
遮罩、可调脚本和复跑命令。
```

[完整提示词](./通用提示词.txt) · [Codex Skill](./animate-still/SKILL.md) · [安装与调用](./先读我.md)

**换图时需要重新定位。** 下面的脚本只适配《港湾夜雨》。处理新图时，让 Codex 按画面重画遮罩、确定固定点并编写对应脚本。发梢、雨雪和倒影适合微动，大幅转身或走路通常需要更多画面信息。

## 保留原来的眨眼，给长发加上风

[试用「长发与眨眼」提示词](https://uuutto.github.io/animate-still/?prompt=hair#prompt) · [查看分层、标定与运行步骤](./animate-still/references/long-hair.md)

附上原图和已经调好的动画脚本。See-through 会生成分层 PSD 和透明部件。按原图标定发根、发梢和遮挡后，Mesh Avatar Studio 的弹簧只驱动长发。原脚本继续绘制眼睛和刘海，合成时逐帧核对指定眼部区域。调风力时可复用拆层结果。

> 用 `$animate-still` 制作这张图。保留原来的眨眼和刘海，让两束长发随风错开摆动，身体、衣领和背景保持静止。先看闭眼和发梢摆到最高处的预览，再导出无声循环。

混合流程另需本地 See-through 权重、兼容的 NVIDIA 显卡、Mesh Avatar Studio 源码和 Node.js。工具包不含第三方模型。普通动图和下方练习仍使用原有依赖。

## 在本地复现《港湾夜雨》

[下载工具包](https://uuutto.github.io/animate-still/downloads/animate-still.zip)并解压，或克隆本仓库。包内有底图、遮罩和脚本，运行这份示例无需 Codex。

准备 Python 3.10+、FFmpeg 和 ffprobe。建议使用带 libx264 的 FFmpeg 6+。在含有 `requirements.txt` 的目录中打开终端，激活虚拟环境后运行以下命令。首次配置可参考[分平台说明](./先读我.md)。

```sh
python -m pip install -r requirements.txt
python harbor/render.py --check
python harbor/render.py --out harbor-loop.mp4
python animate-still/scripts/check_loop.py harbor-loop.mp4 --seconds 10 --fps 30
```

- **看遮罩**　打开 `harbor/.check/areas.png`，对照[底图](./harbor/harbor.png)检查杯柄的空隙。`blink.png` 展示眨眼的几个关键帧。
- **看成片**　当前目录下的 `harbor-loop.mp4` 是 10 秒、300 帧的静音视频。连播两轮，留意接缝处的雨丝是否突然停顿。检查脚本只提示数值异常。
- **改一次雨量**　运行 `python harbor/render.py --rain 0.6 --out harbor-light.mp4`，对照两版的雨。脚本不会覆盖已有成片。

<details>
<summary>导出循环 WebP，或单独调节热气和眨眼</summary>

需要 FFmpeg 支持 libwebp。以下命令将上面的 MP4 转成 20 fps 的无限循环 WebP，并检查时长和帧率。

```sh
ffmpeg -n -v error -i harbor-loop.mp4 -an -vf "fps=20,scale=720:-2:flags=lanczos" -c:v libwebp -quality 82 -loop 0 harbor-loop.webp
python animate-still/scripts/check_loop.py harbor-loop.webp --seconds 10 --fps 20
```

在渲染命令中加 `--steam 1.2` 增强热气，或用 `--no-blink` 关闭眨眼。每次为 `--out` 指定新文件名。

</details>

## 再看三个 8 秒循环

点击插画，在教程里切换原图和动画，拖动进度条看细节。三组作品仅提供压缩预览，工具包只附《港湾夜雨》的完整练习素材。

<p align="center">
  <a href="https://uuutto.github.io/animate-still/?scene=pond"><img src="./docs/assets/pond.webp" width="33%" alt="风过荷塘，观察发梢的先后和荷梗旁的水纹"></a>
  <a href="https://uuutto.github.io/animate-still/?scene=snow"><img src="./docs/assets/snow.webp" width="33%" alt="雪暮道口，观察人物前后的雪花"></a>
  <a href="https://uuutto.github.io/animate-still/?scene=race"><img src="./docs/assets/race.webp" width="29.3%" alt="赛道风起，观察旗角与固定的旗杆"></a>
</p>

**风过荷塘** 看水纹如何绕开荷梗。**雪暮道口** 看雪花从人物身前还是身后经过。**赛道风起** 看旗角飘动时，握在手里的旗杆是否仍然笔直。

<details>
<summary>离线阅读与维护教程</summary>

在[在线教程](https://uuutto.github.io/animate-still/)底部选择「保存离线教程」，可下载内嵌示例和工具包的单个 HTML 文件。

在仓库根目录运行 `python -m http.server 8000 --directory docs`，打开 `http://localhost:8000/`。修改提示词、技能或练习文件后，运行 `python package.py` 刷新提示词、遮罩和工具包。

</details>

方法灵感来自 [シロナガス的原帖](https://x.com/shironagasu_ai/status/2105793357452829056)。使用或分享他人的插画和成片前，请确认授权范围。
