"""Small deterministic checks. Set ANIMATE_STILL_LAB to exercise the real Mesh engine, too."""
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import json
import sys
import unittest

import cv2 as cv
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "animate-still/scripts"))
from split_layers import lab_root, locations, split, digest, validate_project
from hair_motion import Animator, Lock, Scene, Strand, solve, unpad


def engine():
    try:
        return locations(lab_root())["physics"]
    except ValueError:
        return None


class Workflow(unittest.TestCase):
    def test_padding(self):
        for h,w in [(31,42), (42,31), (98,98), (40,80), (40,39)]:
            a=np.arange(h*w, dtype="float32").reshape(h,w)
            n=max(h,w)
            padded=np.zeros((n,n),dtype=a.dtype)
            x,y=(n-w)//2,(n-h)//2
            padded[y:y+h,x:x+w]=a
            np.testing.assert_array_equal(unpad(padded,w,h),a)
            # odd margins after scaling must not shift the coordinate origin
            values=np.indices((n,n),dtype="float32")
            plane=cv.resize(values[0]+values[1],(64,64),interpolation=cv.INTER_LINEAR)
            result=unpad(plane,w,h)
            np.testing.assert_allclose(result[3:-3,3:-3],(values[0]+values[1])[y+3:y+h-3,x+3:x+w-3],atol=.4)

    def test_reuse_and_mismatch(self):
        with TemporaryDirectory() as t:
            root=Path(t)
            job=root/"mesh/projects/测试"
            (job/"split").mkdir(parents=True)
            image=job/"source.png"
            image.write_bytes(b"original")
            output=job/"split/part.png"
            output.write_bytes(b"cutout")
            meta=dict(source_sha256=digest(image), input_sha256=digest(image), resolution=1280,
                      depth_resolution=768, seed=42, steps=30, model="nf4", format=1,
                      outputs={"part.png": digest(output)})
            (job/"split.json").write_text(json.dumps(meta),encoding="utf-8")
            self.assertEqual(split(root, image, "测试"), job)
            with self.assertRaises(ValueError):
                split(root, image, "测试", 768)
            with self.assertRaises(ValueError):
                split(root, image, "../escape")
            output.write_bytes(b"other")
            with self.assertRaises(ValueError):
                validate_project(job)

    @unittest.skipUnless(engine() and engine().exists(), "requires a configured Mesh checkout")
    def test_loop_eyes_and_foreground(self):
        original = np.full((115, 143, 3), 33, dtype=np.uint8)
        art = SimpleNamespace(image=original,h=115,w=143)
        alpha=np.zeros((115,143),"f")
        alpha[17:96,85:104]=1
        strand=Strand([[94,17],[94,40],[92,65],[93,96]],19,14)
        lock=Lock(alpha,[strand],np.full_like(original,207))
        keep=np.zeros_like(alpha)
        keep[20:60,38:91]=1
        front=np.zeros_like(alpha)
        front[68:78,86:111]=1
        def blink(t):
            out=original.copy()
            out[25:45,62:88]=int(80+50*np.cos(np.pi*t))
            return out
        scene=Scene(original.copy(),[lock],blink,keep,front,2,(62,25,26,20))
        clip=Animator(art,scene,engine(),1)
        self.assertLess(clip.error,.0001)
        self.assertGreater(np.ptp(clip.motion[:,:,3,0]),4)
        np.testing.assert_array_equal(clip.motion[:,:,0],0)
        no_wind, _=solve(engine(),[strand],2,0)
        np.testing.assert_allclose(no_wind,0,atol=1e-4)
        np.testing.assert_array_equal(clip.frame(0),clip.frame(120))
        for t in (0,1,10,60,119):
            current=clip.frame(t)
            np.testing.assert_array_equal(current[keep>0],blink(t/60)[keep>0])
            np.testing.assert_array_equal(current[front>0],original[front>0])
        front[30,64]=1
        with self.assertRaises(ValueError):
            Animator(art,scene,engine(),1)


if __name__ == "__main__":
    unittest.main()
