"""Shared image-space adapter. Arrays are BGR uint8, masks float32 0..1, positions in source pixels."""
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable
import json
import subprocess
import numpy as np
import cv2 as cv


def read(path, mode=cv.IMREAD_COLOR):
    im = cv.imdecode(np.fromfile(path, np.uint8), mode)
    if im is None:
        raise ValueError(f"无效图片 {path}")
    return im


def save(path, im):
    ok, data = cv.imencode(path.suffix, im)
    if not ok:
        raise ValueError(f"无法编码 {path}")
    data.tofile(path)


def ease(lo, hi, value):
    t = np.clip((value - lo)/(hi - lo), 0., 1.)
    return (t*t*(3 - 2*t)).astype(np.float32)


def mix(bottom, top, alpha):
    return cv.blendLinear(bottom, top, 1-alpha, alpha)


def unpad(plane, w, h):
    """Invert See-through's floor-centered padding, including odd and landscape images."""
    n = plane.shape[0]
    if n != plane.shape[1]:
        raise ValueError("拆层图应为正方形")
    edge = max(w, h)
    dx, dy = (edge-w)//2, (edge-h)//2
    if all(v*n % edge == 0 for v in (dx, dy, w, h)):
        patch = plane[dy*n//edge:(dy+h)*n//edge, dx*n//edge:(dx+w)*n//edge]
        return cv.resize(patch, (w, h), interpolation=cv.INTER_CUBIC)
    s = n / edge
    inv = np.float32([[s, 0, (dx+.5)*s-.5], [0, s, (dy+.5)*s-.5]])
    return cv.warpAffine(plane, inv, (w, h), flags=cv.WARP_INVERSE_MAP | cv.INTER_CUBIC,
                         borderMode=cv.BORDER_REPLICATE)


class Art:
    def __init__(self, job):
        self.job = job
        self.image = read(job / "source.png")
        self.h, self.w = self.image.shape[:2]

    def part(self, tag):
        if Path(tag).name != tag:
            raise ValueError(tag)
        part = read(self.job / "split/source" / (tag+".png"), cv.IMREAD_UNCHANGED)
        if part.ndim != 3 or part.shape[2] != 4:
            raise ValueError(f"{tag} 缺少透明度")
        raw = unpad(part, self.w, self.h)
        return raw[:, :, :3].copy(), raw[:, :, 3].astype("f") / 255

    def polygon(self, points):
        buf = np.zeros((self.h, self.w), np.uint8)
        cv.fillPoly(buf, [np.int32(points)], 255, lineType=cv.LINE_AA)
        return buf.astype("f") / 255


@dataclass
class Strand:
    nodes: list             # four points from root to tip
    sigma: float            # influence radius in px
    max: float              # driving amplitude in px
    k: float = .62          # spring stiffness
    axis: tuple = (1., -.25)
    phase: float = .0
    lag: float = 1.05
    flutter: float = 0.
    lift: float = .09

    def validate(self):
        p = np.asarray(self.nodes, dtype="f")
        values = [self.sigma, self.max, self.k, *self.axis, self.phase, self.lag, self.flutter, self.lift]
        if (p.shape != (4, 2) or not np.isfinite(p).all() or not np.isfinite(values).all() or
                np.any(np.linalg.norm(np.diff(p, axis=0), axis=1) < .01) or
                self.sigma <= 0 or self.max <= 0 or not .05 <= self.k <= 4 or len(self.axis) != 2):
            raise ValueError("检查发束的四个根梢控制点、半径、振幅、方向和刚度。")


@dataclass
class Lock:
    alpha: np.ndarray
    strands: list[Strand]
    texture: np.ndarray | None = None   # optional edge-corrected original paint
    bind: np.ndarray | None = None      # zero at pins, one where fully flexible
    progress: np.ndarray | None = None  # optional shared bend coordinate across a broad ribbon


@dataclass
class Scene:
    ground: np.ndarray                 # original with only the moving locks removed
    locks: list[Lock]                  # back to front
    legacy: Callable | None = None     # seconds -> original unencoded BGR frame
    keep: np.ndarray | None = None     # legacy coverage, usually eyes + bangs
    protect: np.ndarray | None = None  # stationary foreground, restored last
    seconds: int = 8
    eye: tuple | None = None           # ROI (x,y,w,h) must equal the original blink pass
    events: tuple = ()                 # seconds to inspect, e.g. blink times


def mask(a, shape, label):
    if a is None:
        return np.zeros(shape, "f")
    if (a.shape != shape or not np.isfinite(a).all()
            or a.min() < -.0001 or a.max() > 1.0001):
        raise ValueError(f"{label} 需要与底图等大的 0 到 1 遮罩")
    return np.clip(a, 0, 1).astype("f", copy=False)


def image_array(im, shape):
    if not isinstance(im, np.ndarray) or im.shape != shape or im.dtype != np.uint8:
        raise ValueError(f"期望原尺寸 BGR 图像 {shape}，数据类型为 uint8")
    return im


def solve(engine, strands, seconds, wind):
    for s in strands:
        s.validate()
    if not 0 <= wind <= 2 or not (type(seconds) is int and 1 <= seconds <= 120):
        raise ValueError("风力需在 0 到 2，周期为 1 到 120 整秒。")
    req = dict(seconds=seconds, wind=wind, strands=[asdict(s) for s in strands])
    cmd = ["node", str(Path(__file__).with_name("mesh_motion.mjs")), str(engine)]
    response = subprocess.run(cmd, input=json.dumps(req).encode(), stdout=subprocess.PIPE, check=True)
    result = json.loads(response.stdout)
    curve = np.asarray(result["frames"], dtype="f")
    if curve.shape != (seconds*60, len(strands), 4, 2) or not np.isfinite(curve).all():
        raise ValueError("无效的弹簧位移")
    if np.any(curve[:, :, 0]):
        raise ValueError("发根发生位移")
    return curve, result["error"]


def along(x, y, nodes):
    """Closest point on this strand in rest space, in units of one spring segment."""
    best = np.full(x.shape, np.inf, "f")
    pos = np.zeros_like(x)
    for j, ((ax, ay), (bx, by)) in enumerate(zip(nodes, nodes[1:])):
        dx, dy = bx-ax, by-ay
        u = np.clip(((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy), 0, 1)
        d2 = (x-ax-dx*u)**2+(y-ay-dy*u)**2
        hit = d2 < best
        best[hit], pos[hit] = d2[hit], j+u[hit]
    return best, pos


class Patch:
    """Cache the rest-grid weights. Invert each mesh on a coarse grid, never warp a previous frame."""
    def __init__(self, lock, source, motion, offset):
        h, w = source.shape[:2]
        a = mask(lock.alpha, (h, w), "发束")
        if not lock.strands or a.max() < .01:
            raise ValueError("未找到可动发束。请检查分层、选区和标定。")
        tex = source if lock.texture is None else image_array(lock.texture, source.shape)
        self.index = slice(offset, offset + len(lock.strands))
        reach = int(np.ceil(np.abs(motion[:, self.index]).max())) + 22
        x, y, width, height = cv.boundingRect((a > .0001).astype("uint8"))
        left, top = max(0, x-reach), max(0, y-reach)
        right, bottom = min(w, x+width+reach), min(h, y+height+reach)
        self.roi = region = np.s_[top:bottom, left:right]
        self.a = a[region].copy()
        # Premultiplied paint keeps transparent black pixels out of thin, pale strands.
        self.pixels = np.dstack([np.rint(tex[region]*self.a[..., None]).astype("uint8"),
                                 np.rint(255*self.a).astype("uint8")])
        rh, rw = self.a.shape
        self.size = rw, rh
        ch, cw = (rh+6)//7, (rw+6)//7
        self.scale = np.float32([cw/rw, ch/rh])
        self.fine = np.indices((rh, rw), dtype="f")[::-1].transpose(1, 2, 0).copy()
        self.grid = np.indices((ch, cw), dtype="f")[::-1].transpose(1, 2, 0).copy()
        rest = (self.grid+.5)/self.scale-.5
        x, y = rest[:, :, 0]+left, rest[:, :, 1]+top

        def sample(arr):
            return cv.remap(mask(arr, (h,w), "网格控制"), x, y, cv.INTER_LINEAR,
                            borderMode=cv.BORDER_REPLICATE)

        pin = sample(lock.bind) if lock.bind is not None else 1.
        progress = sample(lock.progress) if lock.progress is not None else None
        # A cut-off canvas edge must stay filled as the lock swings.
        edge = max(6, min(h, w)*.058)
        edge_weight = np.stack([ease(0, edge, np.minimum(x, w-1-x)),
                                ease(0, edge, np.minimum(y, h-1-y))], -1)
        self.edge_weight = edge_weight
        fields = []
        for strand in lock.strands:
            d2, t = along(x, y, strand.nodes)
            g = np.exp(-d2 / strand.sigma**2) * ease(.04, .55, t/3)
            if progress is not None:
                t = .12*t + 2.64*progress
            fields.append((t, g))
        total = sum(g for t, g in fields)
        # In the absence of a custom binding, fade the entire root region as well.
        norm = np.maximum(total, .025 if lock.bind is not None else 1.)
        self.weights = np.stack([
            np.maximum(0, 1-np.abs(t-j))*g/norm*pin
            for t,g in fields for j in range(4)], -1).astype("f", copy=False)

    def paint(self, out, offsets):
        field = self.weights @ offsets[self.index].reshape(-1, 2)
        field *= self.edge_weight
        inv = field
        for _ in range(5):
            inv = cv.remap(field, self.grid-inv*self.scale, None, cv.INTER_LINEAR,
                           borderMode=cv.BORDER_REPLICATE)
        coords = cv.subtract(self.fine, cv.resize(inv, self.size, interpolation=cv.INTER_CUBIC))
        rgba = cv.remap(self.pixels, coords, None, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)
        keep = (255-rgba[:, :, 3]).astype("f")/255
        target = out[self.roi]
        # blendLinear normalizes by total weights, so use premultiplied addition here.
        attenuated = cv.convertScaleAbs(target*keep[..., None])
        cv.add(attenuated, rgba[:, :, :3], dst=target)


class Animator:
    def __init__(self, art, scene, engine, wind):
        self.art, self.scene = art, scene
        shape = art.image.shape
        image_array(scene.ground, shape)
        if not scene.locks or (scene.legacy is None) != (scene.keep is None):
            raise ValueError("需要至少一层长发。原动画和覆盖遮罩须成对提供。")
        self.keep = mask(scene.keep, shape[:2], "原动画")
        self.protect = mask(scene.protect, shape[:2], "固定前景")
        self.has_protect = bool(self.protect.max())
        if scene.eye is not None:
            x,y,w,h = scene.eye
            if (scene.legacy is None or min(x,y)<0 or min(w,h)<=0 or x+w>art.w or y+h>art.h
                    or not np.all(self.keep[y:y+h,x:x+w]==1)
                    or np.any(self.protect[y:y+h,x:x+w])):
                raise ValueError("眼部检查区域必须完整保留原眨眼，不能被固定前景覆盖。")
        strands = [s for layer in scene.locks for s in layer.strands]
        if not strands:
            raise ValueError("发束控制点为空。")
        self.motion, self.error = solve(engine, strands, scene.seconds, wind)
        self.patches, offset = [], 0
        for layer in scene.locks:
            self.patches.append(Patch(layer, art.image, self.motion, offset))
            offset += len(layer.strands)

    def frame(self, tick):
        tick %= len(self.motion)
        out = self.scene.ground.copy()
        for patch in self.patches:
            patch.paint(out, self.motion[tick])
        if self.scene.legacy is not None:
            original = image_array(self.scene.legacy(tick/60), out.shape)
            out = mix(out, original, self.keep)
        if self.has_protect:
            out = mix(out, self.art.image, self.protect)
        if self.scene.eye is not None:
            x,y,w,h = self.scene.eye
            eye = np.s_[y:y+h, x:x+w]
            if not np.array_equal(out[eye], original[eye]):
                raise ValueError(f"眼睛被其他图层改写，时间 {tick/60:.3f}s")
        return out

    def overlay(self):
        base = self.art.image.copy()
        def tint(im, m, bgr):
            return mix(im, np.full_like(im, bgr), m*.6)
        for patch in self.patches:
            base[patch.roi] = tint(base[patch.roi], patch.a, (80,180,255))
        base = tint(base, self.keep, (235,202,40))
        base = tint(base, self.protect, (175,57,234))
        for layer in self.scene.locks:
            for s in layer.strands:
                p = np.int32(s.nodes)
                cv.polylines(base,[p],False,(34,42,61),5,cv.LINE_AA)
                cv.polylines(base,[p],False,(246,248,255),2,cv.LINE_AA)
                for j, point in enumerate(p):
                    cv.circle(base,tuple(point),6 if j else 9,(0,50,246) if j==0 else (254,248,246),-1,cv.LINE_AA)
        return base
