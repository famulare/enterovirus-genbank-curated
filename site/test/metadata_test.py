# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy==2.5.1"]
# ///
"""Check the explorer's interpretation of the release dictionary on fictional records."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))

import contract  # noqa: E402
import summary  # noqa: E402


class MetadataTest(unittest.TestCase):
    def test_summary_module_omits_legacy_data_quality_linter(self):
        self.assertFalse(hasattr(summary, "data_quality"))

    def test_trait_notes_match_the_dictionary(self):
        notes = {trait["id"]: trait.get("note", "") for trait in contract.TRAITS}
        self.assertIn("not_applicable", notes["sequence_scope"])
        self.assertNotIn("other_fragment", notes["sequence_scope"])
        self.assertIn("NA", notes["collection_date_precision"])
        self.assertEqual(contract.RECESSIVE_CATEGORIES["sequence_scope"], ["not_applicable"])


if __name__ == "__main__":
    unittest.main()
