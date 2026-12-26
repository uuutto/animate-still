# 插画微动手记 · Animate Still

让发梢随风轻摆，让雨落在窗外，让水纹绕过荷梗。用 Codex 看图、写脚本和检查边缘，用 Python 与 FFmpeg 在本地把局部动作合成一段无声循环。

**[打开交互教程](https://uuutto.github.io/animate-still/)**　·　[下载工具包 ZIP](https://uuutto.github.io/animate-still/downloads/animate-still.zip)　·　[复制通用提示词](通用提示词.txt)　·　[复现《港湾夜雨》](先读我.md)

<p align="center">
  <a href="https://uuutto.github.io/animate-still/?scene=pond"><img src="docs/assets/pond.webp" height="280" alt="风过荷塘，查看发梢和水纹循环"></a>
  <a href="https://uuutto.github.io/animate-still/?scene=snow"><img src="docs/assets/snow.webp" height="280" alt="雪暮道口，查看分层落雪和眨眼"></a>
  <a href="https://uuutto.github.io/animate-still/?scene=race"><img src="docs/assets/race.webp" height="280" alt="赛道风起，查看旗角和发尾的运动"></a>
</p>

点击上方插画查看对应的 8 秒循环。教程可以切换原图与成片，拖动进度条，在不同时间点对照细节。

## 用自己的图试一次

1. 在能查看图片并执行代码的 Codex 会话里打开一个项目文件夹，附上自己有权使用的插画。
2. 打开[提示词生成器](https://uuutto.github.io/animate-still/#prompt)，选择画面和时长，把生成的内容粘贴到会话里。也可以直接复制下面的简版。
3. 先看运动范围，再看预览。需要修改时，指出哪一处动得不对，以及旁边哪个物体应该保持静止。

> 请实际写代码并运行，把我附的插画做成 8 秒、镜头固定的无声循环。看图选一个主动作，先标出要动和要保护的区域。每帧从同一份底图开始，分层处理遮挡。先看预览并修正重影、变形，再导出 30 fps 的 MP4 和循环 WebP。检查首尾衔接，给我成片、遮罩、脚本与复跑命令。保留原图。

经常制作动图时，可以把 [animate-still](animate-still/) 整个技能目录放到项目的 `.agents/skills/` 下，再在新会话中用 `$animate-still` 调用。也可以直接让 Codex 读取 [SKILL.md](animate-still/SKILL.md) 后按步骤执行。

## 从《港湾夜雨》开始

[![港湾夜雨，点击查看运动范围和成片](docs/assets/cover.jpg)](https://uuutto.github.io/animate-still/#how)

这份练习提供底图、透明遮罩和完整渲染代码。雨被杯身挡住，却能透过杯柄中间的空隙。可以先把雨量改到 60%，观察玻璃、热气和眼睛各自发生了什么变化。

在已准备好 Python 3.10+、FFmpeg 和 ffprobe 的环境里打开仓库根目录。建议先激活虚拟环境。

```sh
python -m pip install -r requirements.txt
python harbor/render.py --check
python harbor/render.py --rain 0.6 --out harbor-loop.mp4
python animate-still/scripts/check_loop.py harbor-loop.mp4 --seconds 10 --fps 30
```

遮罩和关键帧在 `harbor/.check/` 下，视频会写入当前目录。同名文件已有时，请换输出名。[分平台运行说明、WebP 导出与接缝检查](先读我.md)

## 换图前需要知道的事

- 风、水、雪和眨眼适合局部循环。转身、走路或大幅移动镜头需要更多画面信息。
- 示例坐标只匹配配套底图。换图时要重新标注轮廓和固定点，补齐物体移动后露出的背景。
- 公开的三组插画只提供压缩展示预览。《港湾夜雨》是可复现的完整练习。请在使用其他创作者的插画前确认素材的使用范围。

## 维护教程

静态页面位于 [docs](docs/)，用 `python -m http.server 8000 --directory docs` 可在本地预览。修改提示词、技能或练习文件后，运行 `python package.py` 刷新网页用的提示词、遮罩和工具包。在在线教程底部点「保存离线教程」，可以下载一个包含示例和工具包的独立 HTML 文件。

方法灵感来自 [シロナガス的原帖](https://x.com/shironagasu_ai/status/2105793357452829056)。这里记录的是用 Codex 与本地脚本制作插画微动的中文实践。
