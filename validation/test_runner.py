import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import run


class RecorderChecks(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.trace = self.root / "trace.csv"
        self.write(["32,0.032,-4.5,3,-5.74141,3.87054", "32,0.064,-4.5,3,-5.74141,3.90"])
        self.log = self.root / "console.log"
        self.events = ("NAV_TRIAL,original,CONE_MOVED,0.064,0,9.577,0.02946\n"
                       "NAV_VIDEO_OK,original\n")
        self.log.write_text(self.events)

    def write(self, rows):
        self.trace.write_text(",".join(run.FIELDS) + "\n" + "\n".join(rows) + "\n")

    def test_telemetry_crosscheck(self):
        score = run.trace_score(self.trace, "original")
        self.assertEqual(score["status"], "CONE_MOVED")
        self.log.write_text(self.events.replace("9.577", str(score["final_error_m"])))
        self.assertEqual(run.compare(self.root, "original"), score)

    def test_prefixed_native_error(self):
        self.log.write_text("Controller: Error: wb_motor_set_velocity failed\n" + self.events)
        with self.assertRaisesRegex(ValueError, "Simulator or controller error"):
            run.compare(self.root, "original")

    def test_unexpected_world_clock(self):
        self.write(["16,0.016,-4.5,3,-5.74141,3.90"])
        with self.assertRaisesRegex(ValueError, "time step"):
            run.trace_score(self.trace, "original")

    def test_wrong_error_value(self):
        with self.assertRaisesRegex(ValueError, "final_error_m"):
            run.compare(self.root, "original")

    def test_video_sentinel(self):
        self.log.write_text(self.events.splitlines()[0])
        with self.assertRaisesRegex(ValueError, "video completion"):
            run.compare(self.root, "original")

    def test_clock_or_trace_failure(self):
        for rows in [[], ["32,0.032,-4.5,3,-5.74141,3.87054"],
                     ["32,0.064,-4.5,3,-5.74141,3.87054"],
                     ["32,0.032,NaN,3,-5.74141,3.87054"],
                     ["32,0.032,2.74859,-3.25946,-5.74141,3.87054",
                      "32,0.064,-4.5,3,-5.74141,3.87054"]]:
            self.write(rows)
            with self.assertRaises(ValueError):
                run.trace_score(self.trace, "original")

    def test_deadline_7500_ticks(self):
        rows = [f"32,{n*0.032},-4.5,3,-4.05,2.61" for n in range(1,7501)]
        self.write(rows)
        self.assertEqual(run.trace_score(self.trace, "departure")["status"], "TIMEOUT")
        rows[-1] = "32,240,2.74859,-3.25946,-4.05,2.61"
        self.write(rows)
        self.assertEqual(run.trace_score(self.trace, "departure")["status"], "REACHED")

    def test_wall_clock_watchdog(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            run.bounded([sys.executable, "-c", "import time; time.sleep(10)"],
                        self.root, "watchdog.log", .15)

    def test_incomplete_movie(self):
        for duration in [0, 3.3, "NaN"]:
            metadata = dict(streams=[dict(width=960, height=540, duration=duration)])
            with patch.object(subprocess, "check_output", return_value=json.dumps(metadata)):
                with self.assertRaises(ValueError):
                    run.movie(self.root / "unwritten.mp4", 7.2)

    def test_build_previews_in_protocol_order(self):
        records = {n: dict(status="TIMEOUT", seconds=240) for n in run.LAYOUTS}
        text = run.preview_filters(records)
        self.assertTrue(text.index("Original") < text.index("Departure") < text.index("Approach"))
        self.assertEqual(text.count("12x playback"),3)
        self.assertIn("concat=n=3", text)

    def test_partial_summary_never_claims_rate(self):
        self.assertIsNone(run.summarize(self.events.splitlines())["goal_fraction"])


if __name__ == "__main__":
    unittest.main()
