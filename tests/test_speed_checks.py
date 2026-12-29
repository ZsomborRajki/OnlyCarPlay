import json
import unittest
from unittest.mock import patch

import test_speed as speed


def phase(frames=120, cluster=2):
    sent = [i * 1000 / 60 for i in range(frames)]
    buffers = [10, 20] if cluster == 2 else []
    flips = [[i * 66 + 50, 0x1B6, a, 0x1B7, a] for i, a in enumerate(buffers * 15)]
    return dict(dict.fromkeys(speed.METRICS, 0), seconds=2 if frames else 4, start=0, first=100,
                sent=sent, came=frames, decoded=frames, drawn=frames, gl=frames, size=[748, 856],
                outputs=[[100 + i, t + 2] for i, t in enumerate(sent)],
                renders=[[100 + i, t + 2.5] for i, t in enumerate(sent)],
                kind=2, cluster=cluster, buffers=buffers, flips=flips, cluster_writes=len(flips))


class SpeedChecks(unittest.TestCase):
    def test_require_exact_windows(self):
        for count in (0, 108, 114, 119, 121):
            for name, state in (("full view", 2), ("full view (cluster off)", 0)):
                with self.subTest(count=count, name=name), self.assertRaises(ValueError):
                    speed.validate(name, dict(phase(count, state), seconds=2))
        for name, cluster in (("waiting", 1), ("hidden", 0)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                speed.validate(name, phase(120, cluster))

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
        for key, value in (("kind", 1), ("cluster", 0), ("buffers", [5, 6])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                speed.validate("full view", dict(g, **{key: value}))
        for name, frames, state in (("waiting", 0, 1), ("hidden", 0, 0), ("full view (cluster off)", 120, 0)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                speed.validate(name, dict(phase(frames, state), flips=g["flips"][:1], cluster_writes=1))

    def test_accept_requires_complete_valid_story(self):
        rows = [f"count {name} {json.dumps(phase(frames, state))}" for name, frames, state in
                (("waiting", 0, 1), ("full view", 120, 2), ("full view (cluster off)", 120, 0), ("hidden", 0, 0))]
        self.assertEqual(list(speed.measurements("\n".join(rows))), list(speed.PHASES))
        with patch.object(speed.sys, "argv", ["test_speed.py", "--accept"]), patch.object(speed.subprocess, "run") as run:
            run.return_value.returncode = 0
            for bad in (rows[:-1], rows + rows[:1], [rows[0], rows[2].replace(" (cluster off)", ""), *rows[2:]],
                        [rows[0].replace("waiting", "unknown"), *rows[1:]]):
                run.return_value.stdout = "\n".join(bad)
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
