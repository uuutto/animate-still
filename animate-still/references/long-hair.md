# 自动拆层与长发驱动

用于可单独摆动的长发、马尾或绕过肩膀的发束。动作范围以用户要求为准。把额前碎发、眼角、手和发夹单独看清楚。两条马尾可以对应多个控制链，不必按检测到的图层数分配。

## 环境和输入

下文在技能所在目录执行。Python 3.10+ 可启动入口。`--lab` 优先于环境变量 `ANIMATE_STILL_LAB`，其次读取 `~/.codex/animate-still.json` 的 `lab` 字段，例如 `{"lab":"~/citrus-lab"}`。已配置时直接运行检查。请复用本地环境，推理在单独的 Python 子进程内运行，不向外传图。

```sh
python scripts/split_layers.py --check
python scripts/split_layers.py "source.png" --name wind-study
```

首次准备工具目录时，按上游项目说明安装以下独立依赖。以下为已经过验证的组合，重型依赖不加入基础练习的 requirements.txt。

| 工具目录中的相对路径 | 内容 |
|---|---|
| `see-through/` | [See-through](https://github.com/shitagaki-lab/see-through/tree/fc4440db7c076518e313f378e28b1504e9886a95) 量化推理代码，含 `common/` |
| `.venv/` | Python 3.12、支持 CUDA 的 PyTorch、See-through 量化推理与 PSD 导出依赖、NumPy、OpenCV、Pillow |
| `weights/layer_nf4/` | [LayerDiff3D NF4](https://huggingface.co/24yearsold/seethroughv0.0.2_layerdiff3d_nf4) 模型目录 |
| `weights/depth_nf4/` | [Marigold NF4](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4) 模型目录 |
| `mesh/` | [Mesh Avatar Studio](https://github.com/shinshin86/mesh-avatar-studio/tree/cbe7020f559a0fd05b83f51eaf45122c0cfad858)，本地读取 0.11.1 的 `packages/runtime/src/engine/physics.js` |

系统另需 Node.js 22.17+、ffmpeg、ffprobe。使用本地权重和离线推理。原生风力没有固定周期，适配器在内存中把这一项换成周期风，保持上游弹簧和阻尼计算，不写入第三方源码。如果上游接口变化，停止并核对版本。没有离线推理条件时，优先使用同图已验证的缓存。也可以另走手工遮罩和原有曲线流程，如实说明。

## 拆层和标定

1. `split_layers.py` 输出工具目录下的 `mesh/projects/wind-study/`。默认分层分辨率 1280，深度分辨率 768，30 步。保留输入原件。项目内 `source.png` 已统一方向，`split/source.psd` 和 `split/source_depth.psd` 为带方形留边的工作文件。`split/source/` 中是可独立读取的 RGBA 图。存档时不要把图、配方、路径或模型打进公开技能包。
2. 同图同参数复跑会核对输入、工作图、分层和 PSD 的摘要，结果完整才复用。可省略 `--name` 使用图像摘要命名。改变原图或分辨率时换项目。把修边和补绘写进单图配方，避免改动缓存。
3. 在项目中创建可信的 `scene.py`，函数 `prepare(art)` 返回 `Scene`。入口只执行明确指定的本地配方。把之前按图编写的脚本和其依赖放在该项目中，确认导入时不会启动旧的导出或覆盖作品。没有现成眼睛动画时，按原技能的手绘眼睑方法编写 `frame(seconds)`，同一周期、同一坐标。眼睛不可见时可以省略该层。
4. `art.image` 为原尺寸 BGR uint8。`art.part("back hair")` 返回去除方形留边并对齐的 BGR 与 float32 透明度。先看透明度，把误选的斜线、背景和衣物扣掉，检查是否需要区分经过衣物后方和前方的部分。保留原画可见笔触。只在遮挡后露出的区域使用推断纹理或沿原图补绘。所有遮罩与画布同尺寸，范围 0 到 1。若某个部件缺失，重新按图确定边界。
5. 每束用四个从发根到发梢的点。`sigma` 控制影响半径，`max` 是驱动力尺度，单位均为原图像素。`k` 控制弹簧刚度，`axis` 决定摆动方向，`phase` 是起始相位，`lag` 是根梢延迟。沿同一块大面积头发布置相近的链，发带之间略错开。`bind` 在发夹和根部涂 0、可动处渐变到 1，`progress` 可给宽发束指定连续的根梢进度。根据预览调小折叠或触及画框的区域。

下面演示接口。准备一份按该图标定的 `guide.json`，包含 `region`、`head`、`foreground` 三个多边形，`eye` 为 [x,y,宽,高]，`chains` 是由 `nodes`、`sigma`、`max` 等字段组成的列表。示例的局部补洞仅适合简单背景。图层重叠复杂时，先补好独立底板再调用 `Scene`。

```python
import json
import cv2 as cv
import numpy as np
from hair_motion import Lock, Scene, Strand, ease
import original as old

def prepare(art):
    g = json.loads((art.job/"guide.json").read_text(encoding="utf-8"))
    _, alpha = art.part("back hair")
    keep = art.polygon(g["head"])
    front = art.polygon(g["foreground"])
    matte = ease(.12, .88, alpha) * art.polygon(g["region"]) * (1-keep)
    hole = ((matte > .04) & (front < .5)).astype("uint8")
    ground = cv.inpaint(art.image, hole, 3, cv.INPAINT_TELEA)
    tail = Lock(matte, [Strand(**s) for s in g["chains"]])
    return Scene(ground, [tail], legacy=old.frame, keep=keep, protect=front,
                 seconds=8, eye=tuple(g["eye"]), events=tuple(g.get("blinks", [])))
```

## 预览和交付

将下方的 `<PROJECT>` 换成拆层命令返回的项目绝对路径。

```sh
python scripts/hybrid.py "<PROJECT>" "<PROJECT>/scene.py" --wind 1
python scripts/hybrid.py "<PROJECT>" "<PROJECT>/scene.py" --wind 1 --render
```

- 结果在项目的 `runs/` 中。`areas.png` 橙色表示长发，青色表示保留的原动画，粉色为固定前景，红点为发根，白线为链。预览图按 60 Hz 标明时间，`t0102.png` 表示 1.70 秒。看 `preview.jpg`、`eyes.png` 和全尺寸关键帧，重点检查闭眼、发梢极值与接缝。青色区域表示取自原脚本，并非整个区域都发生了运动。
- `--wind 0.35` 可试轻风，`--wind 1` 为校准值。风力只改变长发，原眨眼和刘海保持各自的节奏。渲染时按 60 Hz 物理时间轴独立采样 MP4 30 fps 和 WebP 20 fps。`eye` 应处于 `keep=1` 且 `protect=0` 的区域，合成帧与旧版帧在该范围内有任何像素变化都会报错。无损比对在编码前进行。
- `--render` 生成 `loop.mp4`、`loop.webp`、两份接缝检查与 `result.json`。退出码 2 要复看接缝。换名称重新输出，避免覆盖。预览并检查两轮，交付成片、标定图、独立配方、可调参数和最短复跑方式。
