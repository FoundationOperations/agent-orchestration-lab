import json
from pathlib import Path
import subprocess
import sys
import unittest

from handoff import Invalid, replay

ROOT = Path(__file__).resolve().parent
EVENTS = (ROOT / "examples/revised.jsonl").read_text().splitlines()


class Handoffs(unittest.TestCase):
    def test_revision_discards_approval(self):
        self.assertEqual(replay(EVENTS[:3]).phase, "approved")
        self.assertEqual(replay(EVENTS[:4]).phase, "pending")
        with self.assertRaisesRegex(Invalid, "cannot simulate"):
            replay(EVENTS[:4] + [EVENTS[6].replace('"seq":7', '"seq":5')])

    def test_rejection_requires_revision(self):
        for count, old, new in ((2, "check", "reject"), (3, "approve", "decline")):
            events = EVENTS[:count]
            events[-1] = events[-1].replace(old, new)
            self.assertEqual(replay(events).phase, "blocked")
            with self.assertRaises(Invalid):
                replay(events + [EVENTS[count-1].replace(f'"seq":{count}', f'"seq":{count+1}')])
            updated = json.loads(EVENTS[3])
            updated["seq"] = count + 1
            self.assertEqual(replay(events + [json.dumps(updated)]).phase, "pending")

    def test_role_sequence_revision_and_action(self):
        for key, value in (("role", "planner"), ("seq", 5), ("seq", 8),
                           ("rev", 1), ("rev", 3), ("action", "execute")):
            with self.subTest(key=key, value=value), self.assertRaises(Invalid):
                replay(EVENTS[:6] + [json.dumps({**json.loads(EVENTS[6]), key: value})])

    def test_replay(self):
        with self.assertRaisesRegex(Invalid, "sequence"):
            replay(EVENTS[:2] + EVENTS[1:])

    def test_invalid_records(self):
        for bad in ("", "[]", "{", "{}", '{"seq":1,' + EVENTS[0][1:],
                    '{"extra":0,' + EVENTS[0][1:], EVENTS[0].replace("1", "true"),
                    EVENTS[0].replace("1", "1.0"), EVENTS[0].replace('"planner"', '[]')):
            with self.subTest(bad=bad), self.assertRaises(Invalid):
                replay([bad])

    def test_terminal_states(self):
        for end in ("verify", "fail"):
            retry = json.dumps(dict(seq=9, rev=3, role="planner", action="propose"))
            with self.assertRaises(Invalid):
                replay(EVENTS[:-1] + [EVENTS[-1].replace("verify", end), retry])

    def test_cli(self):
        for name, code, message in (("revised", 0, "verified | revision 2 | 8 events"),
                                    ("failed", 1, "quarantined"),
                                    ("stale", 2, "cannot simulate from pending"),
                                    ("missing", 2, "unreadable journal")):
            with self.subTest(name=name):
                p = subprocess.run([sys.executable, "handoff.py", "--trace",
                                    f"examples/{name}.jsonl"], cwd=ROOT,
                                   capture_output=True, text=True)
                self.assertEqual(p.returncode, code)
                self.assertIn(message, p.stderr if code == 2 else p.stdout)
                if code == 0:
                    self.assertIn("04  r2  planner", p.stdout)

    def test_stdin(self):
        for lines in ([], EVENTS[:3], EVENTS[:7]):
            p = subprocess.run([sys.executable, "handoff.py", "-"], cwd=ROOT,
                               capture_output=True, text=True, input="\n".join(lines))
            self.assertEqual(p.returncode, 1)


if __name__ == "__main__":
    unittest.main()
