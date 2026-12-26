"""港湾夜雨 | 10 秒循环示例。坐标按同目录的 harbor.png 标注。"""
from pathlib import Path
import argparse
import math
import shutil
import subprocess

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parent
FPS, N = 30, 300
BLINKS = (55, 161, 243)   # 每次眨眼开始的帧号（从 0 数起）
TAU = math.tau
rng = np.random.default_rng(3019)
base = cv.imdecode(np.fromfile(ROOT / 'harbor.png', np.uint8), cv.IMREAD_COLOR)
H, W = base.shape[:2]
if (W, H) != (1672, 941):
    raise ValueError('这套坐标只适用于示例底图，请为新图重新标注窗户、杯口和眼睛。')


def glass_mask():
    """先沿窗框内沿描边，再扣除杯子、杯柄和衣袖。"""
    m = np.zeros((795, 1171), np.uint8)
    def fill(xy, value):
        cv.fillPoly(m, [np.array(xy, np.int32)], value, cv.LINE_AA)
    fill([(0, 0), (1167, 0), (1167, 605), (1140, 609), (1125, 617),
          (1112, 630), (1102, 652), (1092, 684), (1055, 715),
          (1042, 731), (0, 789)], 255)
    cv.ellipse(m, (563, 698), (116, 24), 0, 0, 360, 0, -1, cv.LINE_AA)
    fill([(448, 697), (459, 778), (647, 778), (678, 697)], 0)
    fill([(666, 716), (685, 704), (702, 701), (717, 706), (727, 717),
          (731, 732), (726, 752), (705, 773), (648, 773)], 0)
    fill([(668, 746), (677, 742), (688, 726), (696, 721), (705, 721),
          (711, 728), (711, 740), (706, 749), (667, 751)], 255)
    return cv.GaussianBlur(m, (5, 5), 0.9)


glass = glass_mask()
gh, gw = glass.shape
# 让雨丝按整圈运动，各层在 10 秒内下落不同圈数。
streaks = []
for count, lo, hi, light, width in [(468, 5, 9, 34, 1), (222, 10, 15, 61, 1), (57, 16, 21, 55, 2)]:
    for _ in range(count):
        speed = int(rng.integers(lo, hi + 1))
        length = speed * rng.uniform(1.05, 1.9)
        tilt = rng.uniform(.123, .182)
        streaks.append((rng.random(), speed, rng.uniform(0, gw+24), tilt,
                        round(length * tilt * 16), round(length * 16),
                        int(light * rng.uniform(.55, 1.35)), width))

beads = [(rng.random(), rng.uniform(3, gw-3), rng.uniform(-60, gh),
          rng.uniform(1.2, 3.1), rng.uniform(16, 116), int(rng.choice([1, 1, 2])))
         for _ in range(115)]


def rain(frame, f, gain):
    if gain == 0:
        return
    a = np.zeros_like(glass)
    for start, speed, x0, tilt, dx, dy, light, width in streaks:
        y = ((start + speed * f) % 1) * (gh + 64) - 48
        x = (x0 - y * tilt) % (gw + 24) - 10
        x, y = round(x * 16), round(y * 16)
        cv.line(a, (x, y), (x - dx, y + dy), light, width, cv.LINE_AA, 4)
    a = cv.GaussianBlur(a, (5, 5), .73)
    # 玻璃上的水珠先变亮，缓慢下滑、加速，再淡出。
    for start, x, top, size, travel, laps in beads:
        u = (start + laps * f) % 1
        alpha = min(1, u*8, (1-u)*6)
        y = top + travel * (u**2.3 + .018*math.sin(u*TAU*3))
        x += 1.7 * math.sin(.061 * y)
        r = size * (.5 + .5 * alpha)
        p = (round(16*x), round(16*y))
        cv.line(a, p, (p[0], p[1]-round(16*min(travel*u*u, 9*size))),
                round(21*alpha), 1, cv.LINE_AA, 4)
        cv.ellipse(a, p, (round(r*16), round(r*22)), 0, 0, 360,
                   round(30*alpha), -1, cv.LINE_AA, 4)
        cv.ellipse(a, p, (round(r*16), round(r*21)), 0, 18, 129,
                   round(95*alpha), 1, cv.LINE_AA, 4)
        cv.circle(a, (p[0]-round(r*6), p[1]-round(r*10)), 10,
                  round(152*alpha), -1, cv.LINE_AA, 4)
    a = cv.multiply(a, glass, scale=gain/255)
    dst = frame[:gh, :gw]
    # 用浅蓝色在原画上做滤色，避免把远处的暖色灯光涂白。
    for c, weight in enumerate([1., .87, .72]):
        channel = dst[:, :, c]
        dst[:, :, c] = cv.add(channel, cv.multiply(255-channel, a, scale=weight/255))


# 只计算杯口上方的小块区域。把相位沿高度延迟，热气就会向上流动。
sy, sx = np.mgrid[458:708, 415:722].astype(np.float32)
z = np.clip((705 - sy) / 239, 0, 1)
envelope = np.minimum(1, z * 19) * (1-z)**1.35


def vapor(frame, f, gain):
    if gain == 0:
        return
    # 先归一到同一周期，再计算正弦，避免 2π 的浮点舍入误差。
    t = (f % 1) * TAU
    density = np.zeros_like(z)
    for i, (origin, drift, laps, strength) in enumerate(
            [(532, -23, 3, .21), (561, 28, 2, .26), (592, 40, 3, .16)]):
        phase = t*laps - z*8.6 + i*2.1
        curl = t*(laps+2) - z*15 + i*4.1
        bend = (7+z*22)*np.sin(phase) + (2+z*15)*np.cos(curl)
        center = origin + drift*z + bend + 12*z*np.sin(t-5*z)
        width = (5+z*17) * (1 + .2*np.sin(curl+1))
        # 同一股蒸汽同时有清晰内缘与弥散外缘。
        core = np.exp(-.5*((sx-center)/width)**2)
        edge = np.exp(-.5*((sx-center-1.3*width)/(width*1.65))**2)
        density += strength * (.78*core+.47*edge) * (.83+.17*np.cos(phase+1))
    a = cv.GaussianBlur(density*envelope, (0, 0), 2.0)
    a = np.clip(a*gain*1.35, 0, .65)[:, :, None]
    roi = frame[458:708, 415:722]
    roi[:] = np.rint(roi + (np.array([231, 243, 255], np.float32)-roi)*a)


def eyelid(amount):
    """按原画局部坐标画眨眼的中间帧。睫毛在 8 倍分辨率下描曲线。"""
    eye = base[215:325, 1250:1370]
    yy, xx = np.mgrid[:880, :960].astype(np.float32)
    # 眼周皮肤的暖色随高度过渡。只覆盖上眼睑扫过的范围。
    skin = np.stack([93-yy*.004, 146-xx*.005+yy*.004, 237-xx*.009+yy*.002], axis=-1)
    mask = np.zeros(yy.shape, np.uint8)
    cv.fillPoly(mask, [np.int32([(264, 358), (303, 299), (338, 218), (446, 221),
        (582, 260), (749, 475), (576, 681), (385, 753), (349, 679), (350, 475),
        (277, 434)])], 255)
    mask = cv.GaussianBlur(mask, (0, 0), 9)

    def bez(opened, shut):
        pts = (1-amount)*np.array(opened) + amount*np.array(shut)
        s = np.linspace(0, 1, 140)[:, None]
        return np.rint((1-s)**3*pts[0] + 3*s*(1-s)**2*pts[1] +
                       3*s*s*(1-s)*pts[2] + s**3*pts[3]).astype(np.int32)

    top = bez([(286,392),(414,347),(404,174),(677,475)],
              [(291,627),(395,706),(530,630),(669,506)])
    lower = bez([(286,392),(422,476),(375,235),(677,475)],
                [(291,627),(438,791),(607,597),(669,506)])
    if amount < 1:
        boundary = np.interp(xx[0], lower[:,0], lower[:,1])
        mask[yy > boundary + 7] = 0
    lash = np.zeros_like(mask)
    cv.fillPoly(lash, [np.vstack([top, lower[::-1]])], 255, cv.LINE_AA)
    for j, reach in [(29, 87), (41, 65), (53, 42)]:
        x, y = lower[j]
        y2 = y + int(60 * amount) - 6
        cv.fillPoly(lash, [np.int32([[x-6,y-29],[x-reach//2,y-6],
                   [x-reach,y2],[x-25,y+10],[x+17,y-1]])], 255, cv.LINE_AA)
    fold = bez([(346,277),(374,220),(462,244),(578,324)],
               [(372,453),(433,474),(541,441),(597,398)])
    cv.polylines(skin, [fold], False, (64, 106, 197), 9)
    skin[lash>0] = (20, 15, 22)
    mask = cv.max(mask, lash)
    alpha = cv.resize(mask, (120,110), interpolation=cv.INTER_AREA)[:,:,None]/255
    layer = cv.resize(skin, (120,110), interpolation=cv.INTER_AREA)
    return np.rint(eye + alpha*(layer-eye)).astype(np.uint8)


poses = {k: eyelid(k) for k in (.4, .75, 1.)}
blink = {start+j: poses[p] for start in BLINKS
         for j, p in enumerate((.4, 1., 1., .75, .4))}


def frame_at(k, args):
    frame = base.copy()
    rain(frame, k/N, args.rain)
    vapor(frame, k/N, args.steam)
    if not args.no_blink and k % N in blink:
        frame[215:325, 1250:1370] = blink[k % N]
    return frame


def write_png(path, img):
    cv.imencode('.png', img)[1].tofile(path)


def motion_map(args):
    """青色为玻璃遮罩，暖色表示热气和眼睑实际扫过的位置。"""
    layers = np.zeros((H, W, 4), np.uint8)
    if args.rain:
        layers[:gh,:gw,:3] = (243, 202, 55)
        layers[:gh,:gw,3] = glass//2
    if args.steam:
        union = np.zeros((250,307), bool)
        work = base.copy()
        roi = np.s_[458:708,415:722]
        for k in range(N):
            work[roi] = base[roi]
            vapor(work, k/N, args.steam)
            union |= np.any(work[roi] != base[roi], axis=-1)
        layers[roi][union] = (75, 181, 255, 196)
    if not args.no_blink:
        roi = np.s_[215:325,1250:1370]
        for eye in poses.values():
            layers[roi][np.any(eye != base[roi], axis=-1)] = (149, 77, 255, 218)
    return layers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rain', type=float, default=1., help='雨的强度，设为 0 关闭')
    parser.add_argument('--steam', type=float, default=1., help='热气的强度，设为 0 关闭')
    parser.add_argument('--no-blink', action='store_true', help='取消眨眼')
    parser.add_argument('--check', action='store_true', help='仅输出遮罩与动作预览')
    parser.add_argument('--out', type=Path, default=ROOT / 'loop.mp4')
    args = parser.parse_args()
    if args.rain < 0 or args.steam < 0:
        parser.error('强度必须大于或等于 0')
    if not np.array_equal(frame_at(0, args), frame_at(N, args)):
        raise RuntimeError('循环边界不一致')
    if args.check:
        out = ROOT / '.check'
        out.mkdir(exist_ok=True)
        write_png(out / 'rain-mask.png', glass)
        write_png(out / 'areas.png', motion_map(args))
        write_png(out / 'preview.png', frame_at(56,args))
        strip = np.hstack([frame_at(k,args)[215:325,1250:1370] for k in (54,55,56,58)])
        write_png(out / 'blink.png', cv.resize(strip,None,fx=3,fy=3))
        return
    if not shutil.which('ffmpeg'):
        parser.error('请将 ffmpeg 加入 PATH')
    # yuv420p 要求偶数宽高。只向下补一行边缘像素，原图不裁切。
    cmd = ['ffmpeg', '-loglevel', 'error', '-n', '-f', 'rawvideo',
           '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-vf', 'pad=iw:ih+1,fillborders=bottom=1:mode=smear,scale=out_color_matrix=bt709',
           '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '14',
           '-g', str(N), '-sc_threshold', '0', '-threads', '6',
           '-x264-params', f'zones=0,0,q=3/{N-1},{N-1},q=3',
           '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
           '-movflags', '+faststart', str(args.out)]
    if args.out.exists():
        parser.error('已有同名文件。请用 --out 指定新文件名。')
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
        for k in range(N):
            enc.stdin.write(frame_at(k, args).tobytes())
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError('FFmpeg 导出失败')
    print(args.out)


if __name__ == '__main__':
    main()
