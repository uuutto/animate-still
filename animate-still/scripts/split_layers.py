"""Offline See-through staging. Only the inference subprocess needs its Torch environment."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def lab_root(override=None):
    value = override or os.environ.get("ANIMATE_STILL_LAB")
    cfg = Path.home() / ".codex" / "animate-still.json"
    if not value and cfg.is_file():
        value = json.loads(cfg.read_text(encoding="utf-8-sig"))["lab"]
    if not value:
        raise ValueError("请用 --lab 指定本地工具目录，或设置 ANIMATE_STILL_LAB。")
    return Path(value).expanduser().resolve()


def locations(root):
    return {
        "python": root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python"),
        "runner": root / "see-through/inference/scripts/inference_psd_quantized.py",
        "layer": root / "weights/layer_nf4",
        "depth": root / "weights/depth_nf4",
        "physics": root / "mesh/packages/runtime/src/engine/physics.js",
    }


def check(root):
    files = locations(root)
    missing = []
    for key, path in files.items():
        ok = ((path / "model_index.json").is_file() if key in ("layer", "depth") else path.is_file())
        print(f"{'OK' if ok else '缺少'}  {key}  {path}")
        if not ok:
            missing.append(key)
    for cmd in ("node", "ffmpeg", "ffprobe"):
        path = shutil.which(cmd)
        print(cmd, path or "缺少")
        if not path:
            missing.append(cmd)
    if missing:
        raise ValueError("缺少组件 " + ", ".join(missing))
    subprocess.run([str(files["python"]), "-c",
                    "import torch,cv2,PIL,numpy; print('CUDA',torch.cuda.is_available(),"
                    "'Torch',torch.__version__); raise SystemExit(int(not torch.cuda.is_available()))"],
                   check=True, env=offline_env(root))


def offline_env(root):
    repo = root / "see-through"
    return {**os.environ, "PYTHONPATH": os.pathsep.join(map(str, [repo / "common", repo])),
            "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_project(job):
    meta = json.loads((job / "split.json").read_text(encoding="utf-8"))
    if digest(job / "source.png") != meta["source_sha256"]:
        raise ValueError("工作图已更换，请用新项目重新拆层。")
    for key, fingerprint in meta["outputs"].items():
        path = job / "split" / key
        if not path.is_file() or digest(path) != fingerprint:
            raise ValueError(f"拆层结果缺失或变化，另建项目重跑。请在配方中修边，保留缓存原件。{key}")
    return meta


def split(root, image, name=None, resolution=1280):
    tools = locations(root)
    info = {"input_sha256": digest(image), "resolution": resolution,
            "depth_resolution": 768, "seed": 42, "steps": 30, "model": "nf4", "format": 1}
    label = name or f"still-{info['input_sha256'][:12]}-{resolution}"
    projects = (root / "mesh/projects").resolve()
    if not label or label in (".", "..") or any(c in label for c in '/\\:*?"<>|') or label.endswith((" ", ".")):
        raise ValueError("项目名必须是单个文件夹名。")
    job = projects / label
    if job.resolve().parent != projects or job.is_symlink():
        raise ValueError("项目必须位于 mesh/projects 内。")
    if job.exists():
        if not (job / "split.json").is_file():
            raise ValueError("该目录已有其他内容，换一个 --name。")
        meta = validate_project(job)
        if any(meta.get(k) != v for k, v in info.items()):
            raise ValueError("项目对应另一份图片或参数，请换一个 --name。")
        print("复用已核对的拆层结果", job)
        return job
    for key in ("python", "runner", "layer", "depth"):
        if not tools[key].exists():
            raise FileNotFoundError(tools[key])
    projects.mkdir(parents=True, exist_ok=True)
    env = offline_env(root)
    # Publish only after both passes and PSD export complete. Support non-ASCII filenames.
    with tempfile.TemporaryDirectory(prefix=".still-", dir=projects) as tmp:
        staging = Path(tmp) / "job"
        staging.mkdir()
        source = staging / "source.png"
        cmd = ("from PIL import Image,ImageOps; import sys; "
               "im=ImageOps.exif_transpose(Image.open(sys.argv[1])).convert('RGBA'); "
               "im.save(sys.argv[2],compress_level=2)")
        subprocess.run([str(tools["python"]), "-c", cmd, str(image.resolve()), str(source)], env=env, check=True)
        if digest(image) != info["input_sha256"]:
            raise ValueError("读取期间原图发生变化，请重新运行。")
        run = [tools["python"], tools["runner"], "--srcp", source, "--save_dir", staging / "split",
               "--repo_id_layerdiff", tools["layer"], "--repo_id_depth", tools["depth"],
               "--resolution", str(resolution), "--resolution_depth", "768", "--num_inference_steps", "30",
               "--seed", "42", "--save_to_psd", "--no_group_offload", "--quant_mode", "nf4"]
        print("本地拆层中", image, flush=True)
        subprocess.run([str(x) for x in run], cwd=root / "see-through", check=True, env=env)
        out = staging / "split"
        parts = json.loads((out / "source.psd.json").read_text(encoding="utf-8"))
        paths = [out / k for k in ("source.psd", "source_depth.psd", "source.psd.json",
                                   "source/back hair.png", "source/front hair.png", "source/head.png")]
        paths += list((out / "source").glob("*.png"))
        info.update(source_sha256=digest(source), parts=list(parts["parts"]),
                    outputs={p.relative_to(out).as_posix(): digest(p) for p in paths})
        (staging / "split.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        if job.exists():
            raise FileExistsError(job)
        staging.rename(job)
    print("拆层完成", len(info["parts"]), "层", job)
    return job


if __name__ == "__main__":
    if os.name == "nt":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, nargs="?")
    parser.add_argument("--name", help="Private project name under mesh/projects")
    parser.add_argument("--lab", type=Path)
    parser.add_argument("--resolution", type=int, choices=(768, 1024, 1280), default=1280)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        lab = lab_root(args.lab)
        if args.check:
            check(lab)
        if args.image:
            split(lab, args.image, args.name, args.resolution)
        elif not args.check:
            parser.error("请选择底图或 --check。")
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
