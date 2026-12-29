import json
import struct
import unittest
from unittest.mock import patch

import test_speed as speed
from frame_trace import FrameTrace


def phase(frames=120, mirroring=True, kind=2):
    sent = [i * 1000 / 60 for i in range(frames)]
    buffers = [10, 20] if mirroring else []
    flips = [[i * 66 + 50, 0x1B6, a, 0x1B7, a] for i, a in enumerate(buffers * 15)]
    return dict(dict.fromkeys(speed.METRICS, 0), seconds=2 if frames else 4, start=0, first=100,
                sent=sent, came=frames, decoded=frames, drawn=frames, gl=frames, size=[748, 856],
                outputs=[[100 + i, t + 2] for i, t in enumerate(sent)],
                renders=[[100 + i, t + 2.5] for i, t in enumerate(sent)],
                kind=kind, mirroring=mirroring, buffers=buffers, flips=flips, cluster_writes=len(flips))


class SpeedChecks(unittest.TestCase):
    def test_wrong_mip_level_leaves_stale_draws(self):
        g = phase(120, False, kind=1)
        trace = FrameTrace()
        for texture in (11, 13):
            trace.bind(0x0DE1, texture)
            trace.upload(0x0DE1, 0, (748, 856, struct.pack("<II", 0, 98 if texture == 11 else 99)))
        for i, render in enumerate(g["renders"]):
            trace.bind(0x0DE1, 11 if i % 2 == 0 else 13)
            trace.upload(0x0DE1, 1, (748, 856, struct.pack("<II", 0, render[0])), sub=True)
            render[0] = trace.sampled()
            self.assertEqual(render[0], 98 + i % 2)
        with self.assertRaisesRegex(ValueError, "expected frame 100, decoded 100, drew 98"):
            speed.validate("full view (8-inch cluster)", g)

    def test_draw_samples_unit_zero_binding(self):
        trace = FrameTrace()
        trace.bind(0x0DE1, 11)
        trace.upload(0x0DE1, 0, (748, 856, struct.pack("<II", 0, 100)))
        trace.unit = 0x84C1
        trace.bind(0x0DE1, 13)
        trace.upload(0x0DE1, 0, (748, 856, struct.pack("<II", 0, 101)))
        self.assertEqual(trace.sampled(), 100)
        trace.unit = 0x84C0
        trace.bind(0x0DE1, 13)
        self.assertEqual(trace.sampled(), 101)
        trace.upload(0x0DE1, 0, (748, 856, struct.pack("<II", 0, 102)), sub=True)
        self.assertEqual(trace.sampled(), 102)
        trace.bind(0x0DE1, 11)
        self.assertEqual(trace.sampled(), 100)
        trace.bind(0x0DE1, 0)
        self.assertIsNone(trace.sampled())

    def test_require_exact_windows(self):
        for count in (0, 108, 114, 119, 121):
            for name, mirroring, kind in (("full view", True, 2), ("full view (8-inch cluster)", False, 1)):
                with self.subTest(count=count, name=name), self.assertRaises(ValueError):
                    speed.validate(name, dict(phase(count, mirroring, kind), seconds=2))
        for name in ("waiting", "hidden"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                speed.validate(name, phase(120, False, kind=2))

    def test_validate_every_sample(self):
        g = phase()
        for key in ("renders", "outputs"):
            samples = g[key]
            for bad in (samples[:-1], [samples[1], *samples[1:]], [[100, 4], *samples[1:]]):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    speed.validate("full view", dict(g, **{key: bad}))
        g["sent"][20] += 1
        with self.assertRaises(ValueError):
            speed.validate("full view", g)

    def test_sustained_mirror(self):
        g = phase()
        for flips in ([], g["flips"][:29], [[t, r1, 10, r2, 10] for t, r1, _, r2, _ in g["flips"]],
                      [[i, *f[1:]] for i, f in enumerate(g["flips"])]):
            with self.subTest(count=len(flips)), self.assertRaises(ValueError):
                speed.validate("full view", dict(g, flips=flips, cluster_writes=len(flips)))
        for key, value in (("kind", 1), ("mirroring", False), ("buffers", [5, 6])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                speed.validate("full view", dict(g, **{key: value}))
        for name, frames, kind in (("waiting", 0, 2), ("hidden", 0, 2), ("full view (8-inch cluster)", 120, 1)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                speed.validate(name, dict(phase(frames, False, kind), flips=g["flips"][:1], cluster_writes=1))
            with self.subTest(name=name, buffers=True), self.assertRaises(ValueError):
                speed.validate(name, dict(phase(frames, False, kind), buffers=[10, 20]))
        with self.assertRaises(ValueError):
            speed.validate("full view (8-inch cluster)", phase(120, False, kind=2))

    def test_accept_requires_complete_valid_story(self):
        rows = [f"count {name} {json.dumps(phase(frames, mirroring, kind))}" for name, frames, kind, mirroring in
                (("waiting", 0, 2, False), ("full view", 120, 2, True),
                 ("hidden", 0, 2, False), ("full view (8-inch cluster)", 120, 1, False))]
        self.assertEqual(list(speed.measurements("\n".join(rows))), list(speed.PHASES))
        with patch.object(speed.sys, "argv", ["test_speed.py", "--accept"]), patch.object(speed.subprocess, "run") as run:
            for bad in (
                (rows[:3], []),
                (rows[:3], rows[3:] + rows[:1]),
                (rows[:3], [rows[3].replace(" (8-inch cluster)", "")]),
                ([rows[0].replace("waiting", "unknown"), *rows[1:3]], rows[3:]),
            ):
                run.side_effect = [
                    type("R", (), {"returncode": 0, "stdout": "\n".join(part)})() for part in bad
                ]
                with patch("builtins.open") as opened, self.assertRaises(SystemExit) as result:
                    speed.main()
                self.assertIn("FAILED", str(result.exception))
                opened.assert_not_called()

    def test_exact_work_budgets(self):
        for metric, old, limit in (("redraws", 120, 122), ("cluster_writes", 30, 33),
                                   ("gl", 0, 0), ("calls", 0, 0)):
            with self.subTest(metric=metric):
                self.assertTrue(speed.within_budget(metric, limit, old))
                self.assertFalse(speed.within_budget(metric, limit + 1, old))


if __name__ == "__main__":
    unittest.main()
