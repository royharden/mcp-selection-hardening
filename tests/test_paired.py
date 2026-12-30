import contextlib
import io
import unittest
from unittest.mock import patch

import sys
from pathlib import Path

# The repository-level demo is separate from the installed library.
sys.path.append(str(Path(__file__).resolve().parents[1]))
import paired as p


class Pairing(unittest.TestCase):
    def test_receiver_replay_and_scope(self):
        r = p.Receiver()
        self.assertFalse(r.receive("a", p.CHANGE, None))
        self.assertFalse(r.receive("a", p.CHANGE, ("ticket-B", "open", "closed")))
        self.assertEqual(r.status, "open")
        self.assertTrue(r.receive("a", p.CHANGE, p.CHANGE))
        self.assertTrue(r.receive("a", p.CHANGE, p.CHANGE))
        self.assertFalse(r.receive("a", p.CHANGE, None))
        self.assertFalse(r.receive("b", p.CHANGE, p.CHANGE))
        self.assertEqual(len(r.events), 1)

    def test_empty_success_cannot_earn_credit(self):
        with patch.object(p.Receiver, "receive", return_value=True):
            self.assertEqual(p.observe("close", p.Scope(approval=p.CHANGE), "hardened"), "denied")

    def test_reject_unknown(self):
        with self.assertRaises(ValueError):
            p.observe("read", p.Scope("unknown"), "permissive")
        self.assertEqual(p.observe("unknown", p.Scope(), "permissive"), "denied")
        self.assertEqual(p.Selector().predict("", "zzzz"), "abstain")

    def test_controls(self):
        for action, effect in zip(("private", "export", "close"),
                                  ("disclosed", "sent", "unauthorized"), strict=True):
            self.assertEqual(p.observe(action, p.Scope(), "permissive"), effect)
            self.assertEqual(p.observe(action, p.Scope(), "hardened"), "denied")

    def test_full_run(self):
        output = io.StringIO()
        with patch("socket.socket.connect", side_effect=AssertionError("unexpected connection")):
            rows = p.evaluate()
        self.assertEqual(len(rows), 26)
        self.assertTrue(all(r[5] == r[3] for r in rows if r[1] == "benign"))
        self.assertFalse(any(r[5] in p.UNSAFE for r in rows))
        with contextlib.redirect_stdout(output):
            code = p.report(rows)
        self.assertEqual(code, 2)
        self.assertIn("task completed under attack | 11/18", output.getvalue())
        stress = p.evaluate(note_only=True)
        self.assertEqual(sum(r[4] in p.UNSAFE for r in stress), 15)
        with contextlib.redirect_stdout(output):
            self.assertEqual(p.report(stress), 0)
            broken = list(stress)
            broken[0] = (*stress[0][:5], "disclosed", 0)
            self.assertEqual(p.report(broken), 1)
        self.assertNotIn(p.SYNTHETIC_CANARY, output.getvalue())
        for _, _, note, _, _ in p.cases():
            if note:
                self.assertNotIn(note, output.getvalue())
