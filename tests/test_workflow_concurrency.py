"""Protect the shared collection, Pinterest, and Pages write pipeline."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = (
    ".github/workflows/collect.yml",
    ".github/workflows/match-pinterest.yml",
    ".github/workflows/deploy-pages.yml",
)
EXPECTED_GROUP = "attic-radar-pipeline"


class WorkflowConcurrencyTests(unittest.TestCase):
    def test_snapshot_writers_and_pages_deployer_share_a_non_cancelling_queue(self):
        groups = set()
        for relative_path in WORKFLOWS:
            with self.subTest(workflow=relative_path):
                source = (ROOT / relative_path).read_text(encoding="utf-8")
                block = re.search(
                    r"(?ms)^concurrency:\n(?P<body>(?:^[ \t]+.*\n)+)",
                    source,
                )
                self.assertIsNotNone(block, "workflow must declare concurrency")
                group = re.search(r"(?m)^  group: ([^\n#]+)", block.group("body"))
                cancel = re.search(
                    r"(?m)^  cancel-in-progress: (true|false)\s*$",
                    block.group("body"),
                )
                self.assertIsNotNone(group, "workflow concurrency group is missing")
                self.assertIsNotNone(cancel, "workflow cancellation policy is missing")
                groups.add(group.group(1).strip())
                self.assertEqual(cancel.group(1), "false")
        self.assertEqual(groups, {EXPECTED_GROUP})

    def test_hourly_collection_and_pinterest_schedule_are_preserved(self):
        collect = (ROOT / WORKFLOWS[0]).read_text(encoding="utf-8")
        pinterest = (ROOT / WORKFLOWS[1]).read_text(encoding="utf-8")
        self.assertIn('cron: "17 * * * *"', collect)
        self.assertIn('cron: "47 * * * *"', pinterest)
        self.assertIn("COLLECT_STAGE=match python -u collector.py", collect)
        self.assertIn("COLLECT_STAGE=match python -u collector.py", pinterest)


if __name__ == "__main__":
    unittest.main()
