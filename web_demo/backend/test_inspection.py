import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .inspection import Ledger, Tracker
else:
    from inspection import Ledger, Tracker


def detection(x):
    return dict(category="PET", confidence=80,
                bounding_polygon=[[x, 0], [x+20, 0], [x+20, 20], [x, 20]])


class InspectionTests(unittest.TestCase):
    def test_tracks(self):
        tracker = Tracker()
        self.assertEqual(len(tracker.update([detection(0), detection(80)])), 2)
        tracker.update([])
        frame = [detection(78), detection(3), detection(4)]
        self.assertEqual(len(tracker.update(frame)), 1)
        self.assertEqual([i["number"] for i in frame], [2, 1, 3])
        for _ in range(5):
            tracker.update([])
        self.assertEqual(tracker.update([detection(0)])[0]["number"], 4)

    def test_review_and_reopen(self):
        with TemporaryDirectory(dir=Path(__file__).parent) as folder:
            path = Path(folder) / "test.sqlite3"
            ledger = Ledger(path, ["PET", "PP"])
            tracker = Tracker()
            items = tracker.update([detection(0), detection(80)])
            ledger.record("camera", tracker.batch, [(i, b"test") for i in items])
            a, b = [i["id"] for i in items]
            self.assertEqual(ledger.thumbnail(a), b"test")
            self.assertFalse(ledger.decide(a, "segregate", "A"))
            with self.assertRaises(ValueError):
                ledger.decide(a, "verify", "A", "unknown")
            with self.assertRaises(ValueError):
                ledger.decide(a, "verify", "  ", "PET")
            self.assertTrue(ledger.decide(a, "verify", "A", "PP"))
            self.assertFalse(ledger.decide(a, "verify", "A", "PET"))
            self.assertTrue(ledger.decide(b, "reject", "A"))
            self.assertFalse(ledger.decide(b, "segregate", "B"))
            self.assertEqual(ledger.report()["counts"]["PP"]["segregated"], 0)
            self.assertTrue(ledger.decide(a, "segregate", "B"))
            self.assertFalse(ledger.decide(a, "segregate", "B"))
            report = Ledger(path, ["PET", "PP"]).report(batch=tracker.batch)
            self.assertEqual(len(report["items"]), 2)
            self.assertEqual(report["counts"]["PP"], dict(verified=1, segregated=1))
            self.assertEqual(report["counts"]["PET"]["verified"], 0)


if __name__ == "__main__":
    unittest.main()
