"""Acceptance tests: the directory's "Last updated" date.

Standard library only. Run with:

    python3 -m unittest discover -s tests -t .

The site shows tally-data.json's "generated" field as "Last updated". Nothing
writes that field for us: every change to tally-data.json is made by hand or by
an agent, so it went stale (it said 20 November 2026 through six later updates).
This test fails a change to tally-data.json that does not also move the date on
to at least the day of the commit that last changed the file.

It reads git history, so it needs a full clone (checks.yml fetches one). In a
shallow clone the history is cut off and the test is skipped.
"""

import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


class LastUpdated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(ROOT / "tally-data.json", encoding="utf-8") as f:
            cls.generated = json.load(f)["generated"]

    def test_generated_is_a_date(self):
        self.assertRegex(self.generated, DATE)

    def test_generated_is_not_older_than_the_last_change(self):
        try:
            if git("rev-parse", "--is-shallow-repository") == "true":
                self.skipTest("shallow clone: no history to compare against")
            last_change = git("log", "-1", "--format=%cs", "--", "tally-data.json")
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("not a git checkout")
        if not last_change:
            self.skipTest("tally-data.json has no commits yet")
        self.assertGreaterEqual(
            self.generated, last_change,
            f'tally-data.json changed on {last_change} but "generated" still says {self.generated}. '
            "Set it to the date of the change: the site shows it as Last updated.",
        )


if __name__ == "__main__":
    unittest.main()
