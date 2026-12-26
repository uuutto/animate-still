"""Decode local silent H.264 MP4 / looping WebP files. Exit 1 on invalid specs, 2 on a motion warning."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from PIL import Image, ImageSequence


class Changes:
    """Keep only the first and previous images, plus one scalar per transition."""
    def __init__(self, roi):
        self.roi = roi
        self.first = self.prev = None
        self.deltas = []

    @staticmethod
    def delta(a, b):
        return float(np.abs(np.subtract(a, b, dtype=np.int16)).mean())

    def add(self, im):
        if self.roi:
            x, y, w, h = self.roi
            if min(x, y) < 0 or min(w, h) < 1 or x+w > im.shape[1] or y+h > im.shape[0]:
                raise ValueError("检查区域超出成片尺寸")
            im = im[y:y+h, x:x+w].copy()
        if self.prev is None:
            self.first = im
        else:
            self.deltas.append(self.delta(self.prev, im))
        self.prev = im

    def inspect(self):
        if not self.deltas:
            raise ValueError("至少需要两帧")
        seam = self.delta(self.prev, self.first)
        med, p95 = np.percentile(self.deltas, [50, 95])
        print(f"  RGB 平均绝对差  中位 {med:.4f}  P95 {p95:.4f}  末帧到首帧 {seam:.4f}")
        flags = []
        if max(self.deltas) == 0:
            flags.append("检查区域没有可见变化")
        elif seam > max(2 * p95, 0.02):
            flags.append("接缝处变化偏大，检查是否跳帧")
        elif seam == 0 and med > 0:
            flags.append("末帧和首帧像素相同，检查是否重复写帧")
        return flags


def mp4(path, changes):
    info = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)])
    streams = json.loads(info)["streams"]
    if any(s["codec_type"] == "audio" for s in streams):
        raise ValueError("存在音轨")
    video = next((s for s in streams if s["codec_type"] == "video"), None)
    if not video or video.get("codec_name") != "h264":
        raise ValueError("找不到 H.264 视频轨")
    w, h = video["width"], video["height"]
    fps = Fraction(video["avg_frame_rate"])
    size = w * h * 3
    cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-xerror", "-noautorotate",
           "-i", str(path), "-map", "0:v:0", "-fps_mode", "passthrough",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        try:
            while buf := proc.stdout.read(size):
                if len(buf) != size:
                    raise ValueError("末帧不完整")
                changes.add(np.frombuffer(buf, np.uint8).reshape(h, w, 3))
        finally:
            proc.stdout.close()
            if sys.exc_info()[0] is not None:
                proc.kill()
        if proc.wait():
            raise ValueError("FFmpeg 解码失败")
    n = len(changes.deltas) + 1
    if "nb_frames" in video and n != int(video["nb_frames"]):
        raise ValueError("解码帧数和视频记录不一致")
    duration = float(video["duration"]) if "duration" in video else n / float(fps)
    if abs(duration - n / float(fps)) > 0.002:
        raise ValueError("帧率、时长与解码帧数不符")
    return w, h, duration, "H.264 · 静音"


def webp(path, changes):
    ms = 0
    with Image.open(path) as im:
        if im.format != "WEBP" or not im.is_animated or im.info.get("loop") != 0:
            raise ValueError("需要设置无限循环的动态 WebP")
        for frame in ImageSequence.Iterator(im):
            frame.load()
            dt = frame.info.get("duration", 0)
            if dt <= 0:
                raise ValueError("WebP 帧时长无效")
            ms += dt
            changes.add(np.asarray(frame.convert("RGB")))
        return *im.size, ms/1000, "WebP · 无限循环"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("files", type=Path, nargs="+")
    p.add_argument("--seconds", type=float, help="目标秒数")
    p.add_argument("--fps", type=float, help="目标平均帧率，多文件时对每个文件生效")
    p.add_argument("--roi", type=int, nargs=4, metavar=("X", "Y", "W", "H"), help="成品坐标")
    args = p.parse_args()
    warning = failed = False
    for path in args.files:
        print(path.name)
        try:
            reader = {".mp4": mp4, ".webp": webp}.get(path.suffix.lower())
            if not reader:
                raise ValueError("仅支持 MP4 / WebP")
            changes = Changes(args.roi)
            w, h, sec, desc = reader(path.resolve(strict=True), changes)
            n = 1 + len(changes.deltas)
            fps = n / sec
            print(f"  {desc} · {w}×{h} · {n} 帧 · {sec:.3f} 秒 · {fps:.3f} fps")
            if args.seconds is not None and abs(sec - args.seconds) > 0.002:
                raise ValueError(f"目标时长为 {args.seconds} 秒")
            if args.fps is not None and abs(fps - args.fps) > .01:
                raise ValueError(f"目标帧率为 {args.fps} fps")
            for msg in changes.inspect():
                print("  提醒  " + msg)
                warning = True
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError, ArithmeticError) as exc:
            print("  失败  " + str(exc))
            failed = True
    print("差值只帮助定位异常。请在播放器里连看两轮，并放大检查细节。")
    return 1 if failed else (2 if warning else 0)


if __name__ == "__main__":
    sys.exit(main())
