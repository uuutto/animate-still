"""Preview or export a local animate-still recipe with See-through and Mesh Avatar Studio."""
from pathlib import Path
import argparse
import json
import os
import runpy
import shutil
import subprocess
import sys
import time

from split_layers import lab_root, locations, validate_project


def review(anim, folder):
    n = len(anim.motion)
    first = anim.frame(0)
    if not np.array_equal(first, anim.frame(n)):
        raise ValueError("片头与虚拟周期末帧不一致")
    # Inspect the most mobile tip's extrema, the seam and user-selected blink samples.
    flat = anim.motion[:, :, -1, :].reshape(n, -1)
    track = flat[:, np.argmax(np.ptp(flat, axis=0))]
    times = {0, 2, n-2, int(track.argmax()), int(track.argmin()), n//4, n//2, 3*n//4}
    times.update(round(t*60) % n for t in anim.scene.events)
    width = min(420, anim.art.w)
    height = round(anim.art.h*width/anim.art.w)
    while len(times)%3 and len(times)<n:
        order = sorted(times) + [n]
        start, end = max(zip(order, order[1:]), key=lambda pair: pair[1]-pair[0])
        times.add((start+end)//2)
    labels = []
    eyes = []
    for t in sorted(times):
        im = first if t == 0 else anim.frame(t)
        save(folder / f"t{t:04d}.png", im)
        thumb = cv.resize(im, (width, height), interpolation=cv.INTER_AREA)
        thumb = cv.copyMakeBorder(thumb, 0, 31, 0, 0, cv.BORDER_CONSTANT, value=(36,30,21))
        cv.putText(thumb, f"{t/60:.3f} s", (12, height+22), cv.FONT_HERSHEY_SIMPLEX,
                   .54, (87,196,255), 1, cv.LINE_AA)
        labels.append(thumb)
        if anim.scene.eye:
            x,y,w,h = anim.scene.eye
            eyes.append(im[y:y+h, x:x+w].copy())
    def sheet(images):
        return np.vstack([np.hstack(images[i:i+3]) for i in range(0, len(images), 3)])
    save(folder / "preview.jpg", sheet(labels))
    if eyes:
        save(folder / "eyes.png", sheet(eyes))
    return sorted(times)


def encoder(path, width, height, fps):
    cmd = ["ffmpeg", "-nostdin", "-n", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0", "-an"]
    if path.suffix == ".mp4":
        cmd.extend(["-vf", "scale=out_color_matrix=bt709", "-c:v", "libx264",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                    "-pix_fmt", "yuv420p", "-threads", "6", "-preset", "veryfast",
                    "-crf", "14", "-movflags", "+faststart"])
    else:
        cmd.extend(["-c:v", "libwebp_anim", "-quality", "90", "-loop", "0", "-compression_level", "3"])
    return subprocess.Popen([*cmd, str(path)], stdin=subprocess.PIPE)


def export(anim, folder):
    w,h = anim.art.w, anim.art.h
    small = min(w, 720), max(1, round(h*min(w,720)/w))
    mp4, webp = folder/"loop.mp4", folder/"loop.webp"
    n = len(anim.motion)
    if not shutil.which("ffprobe"):
        raise FileNotFoundError("ffprobe")
    with encoder(mp4, w+w%2, h+h%2, 30) as movie, encoder(webp, *small, 20) as web:
        for tick in range(n):
            if tick%2 and tick%3:
                continue
            im = anim.frame(tick)
            if tick%2 == 0:
                even = cv.copyMakeBorder(im, 0, h%2, 0, w%2, cv.BORDER_REPLICATE) if (h%2 or w%2) else im
                movie.stdin.write(even.tobytes())
            if tick%3 == 0:
                web.stdin.write(cv.resize(im, small, interpolation=cv.INTER_AREA).tobytes())
            if tick%60 == 0:
                print(f"渲染 {tick//60}/{n//60} s", flush=True)
        for worker in (movie,web):
            worker.stdin.close()
            if worker.wait():
                raise RuntimeError("编码失败")
    check = Path(__file__).with_name("check_loop.py")
    flags = []
    for path, fps in ((mp4, 30), (webp, 20)):
        cmd = [sys.executable, str(check), str(path), "--seconds", str(n//60), "--fps", str(fps)]
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                           encoding="utf-8", env={**os.environ, "PYTHONIOENCODING":"utf-8"})
        print(r.stdout, flush=True)
        (folder / f"check-{path.suffix[1:]}.txt").write_text(r.stdout, encoding="utf-8")
        if r.returncode == 2:
            flags.append(path.name)
        elif r.returncode:
            raise RuntimeError("成片解码或规格检查失败")
    return flags


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Project folder created by split_layers.py")
    parser.add_argument("recipe", type=Path, help="Explicitly selected, trusted Python file defining prepare(art)")
    parser.add_argument("--lab", type=Path)
    parser.add_argument("--wind", type=float, default=1.)
    parser.add_argument("--name", help="New run folder name (will never overwrite an existing run)")
    parser.add_argument("--render", action="store_true", help="Also export MP4 and WebP")
    opts = parser.parse_args()
    root = lab_root(opts.lab)
    paths = locations(root)
    py = paths["python"]
    if py.is_file() and Path(sys.prefix).resolve() != (root / ".venv").resolve():
        return subprocess.call([str(py), str(Path(__file__).resolve()), *sys.argv[1:]],
                               env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE":"1"})
    global cv, np, save
    import cv2 as cv
    import numpy as np
    from hair_motion import Art, Animator, save
    cv.setNumThreads(4)
    project = opts.project.resolve(strict=True)
    if project.parent != (root / "mesh/projects").resolve():
        raise ValueError("请选择拆层命令返回的 mesh/projects 下的项目文件夹。")
    recipe = opts.recipe.resolve(strict=True)
    if recipe.suffix != ".py":
        raise ValueError("配方应是本地 Python 脚本")
    meta = validate_project(project)
    name = opts.name or ("render-" if opts.render else "review-") + time.strftime("%Y%m%d-%H%M%S")
    runs = project / "runs"
    folder = runs / name
    if (runs.resolve().parent != project or folder.resolve().parent != runs.resolve()
            or Path(name).name != name or ":" in name or name.endswith((" ", "."))):
        raise ValueError("输出名必须是单个文件夹名")
    if folder.exists():
        raise FileExistsError(f"已有输出，换一个 --name。{folder}")
    sys.path.insert(1, str(recipe.parent))
    art = Art(project)
    scene = runpy.run_path(str(recipe))["prepare"](art)
    anim = Animator(art, scene, paths["physics"], opts.wind)
    folder.mkdir(parents=True)
    save(folder / "areas.png", anim.overlay())
    frames = review(anim, folder)
    print("已生成运动范围和关键帧", folder, flush=True)
    flags = export(anim, folder) if opts.render else []
    stats = dict(source=meta["source_sha256"], recipe=recipe.name, seconds=scene.seconds,
                 wind=opts.wind, source_wh=[art.w,art.h], split_parts=meta["parts"],
                 strands=anim.motion.shape[1], settled_error_px=anim.error,
                 preview_ticks=frames, eye_roi=scene.eye, loop_warnings=flags,
                 checked_eye_ticks=(scene.seconds*40 if opts.render else len(frames)) if scene.eye else 0)
    (folder/"result.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print("输出", folder)
    return 2 if flags else 0


if __name__ == "__main__":
    if os.name == "nt":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.CalledProcessError, RuntimeError) as exc:
        sys.exit(str(exc))
