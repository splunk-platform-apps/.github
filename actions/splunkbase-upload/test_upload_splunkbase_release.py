import unittest

from upload_splunkbase_release import release_notes_match


class ReleaseNotesMatchTests(unittest.TestCase):
    def test_accepts_splunkbase_markdown_formatting(self):
        expected = "### Fixed\n\n- Ingest compliance data.\n"
        actual = "### Fixed\n\n* Ingest compliance data."

        self.assertTrue(release_notes_match(expected, actual))

    def test_rejects_missing_or_changed_notes(self):
        expected = "- Ingest compliance data.\n"

        for actual in (None, "", 42, "* Ingest usage data."):
            with self.subTest(actual=actual):
                self.assertFalse(release_notes_match(expected, actual))

    def test_distinguishes_empty_notes_from_a_missing_field(self):
        self.assertTrue(release_notes_match("", ""))
        self.assertFalse(release_notes_match("", None))

    def test_rejects_changes_to_literal_markers_in_code(self):
        expected = "- Update the example.\n\n```diff\n- old config\n```\n"
        actual = "* Update the example.\n\n```diff\n* old config\n```"

        self.assertFalse(release_notes_match(expected, actual))

    def test_rejects_changes_to_list_structure(self):
        expected = "- First item\n- Second item\n"
        actual = "- First item\n* Second item"

        self.assertFalse(release_notes_match(expected, actual))


if __name__ == "__main__":
    unittest.main()
