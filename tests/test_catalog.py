"""Regression tests using synthetic catalogs and temporary files."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from model_tier_lint import lint, lint_file
from model_tier_lint.cli import main


class CatalogTests(unittest.TestCase):
    def test_reject_non_array_and_non_object(self):
        for root in (None, {}, "text", 42):
            with self.subTest(root=root):
                self.assertEqual(lint(root), ["catalog must be a JSON array"])
        self.assertEqual(
            lint([[], None]), ["entry 0: not an object", "entry 1: not an object"]
        )

    def test_required_strings_before_membership_checks(self):
        for value in (None, "", " \t", 0, True, [], {}):
            with self.subTest(value=value):
                errors = lint([{"model_id": value, "tier": value}])
                self.assertEqual(len(errors), 2)
                self.assertIn("model_id", errors[0])
                self.assertIn("tier", errors[1])

    def test_duplicate_locations_and_unknown_tiers_are_value_free(self):
        entries = [
            {"model_id": "PRIVATE_ID", "tier": "CUSTOM_TIER"},
            {"model_id": "PRIVATE_ID", "tier": "REJECTED_TIER"},
            {"model_id": "PRIVATE_ID", "tier": "CUSTOM_TIER"},
        ]
        self.assertEqual(
            lint(entries, {"CUSTOM_TIER"}),
            [
                "entry 1: duplicate model_id (first seen at entry 0)",
                "entry 1: unknown tier",
                "entry 2: duplicate model_id (first seen at entry 0)",
            ],
        )

    def test_custom_tiers_replace_defaults_and_ids_are_exact(self):
        entries = [{"model_id": "A", "tier": "T1"}, {"model_id": "a", "tier": "T1"}]
        self.assertEqual(lint(entries), [])
        for tiers in (set(), {"t1"}):
            self.assertEqual(
                lint(entries, tiers), ["entry 0: unknown tier", "entry 1: unknown tier"]
            )


class FileTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "catalog.json"

    def check_invalid(self, raw, reason):
        self.path.write_text(raw, encoding="utf-8")
        valid, errors = lint_file(self.path)
        self.assertFalse(valid)
        self.assertIn(reason, errors[0])

    def test_custom_tiers_and_metadata(self):
        entry = {"model_id": "a", "tier": "review", "metadata": {"cost": 1.25}}
        self.path.write_text(json.dumps([entry]), encoding="utf-8")
        self.assertEqual(lint_file(self.path, {"review"}), (True, []))
        self.assertEqual(lint_file(str(self.path)), (False, ["entry 0: unknown tier"]))

    def test_duplicate_keys_including_escaped_names(self):
        for raw in (
            '[{"model_id":"a","tier":"T1","tier":"T2"}]',
            r'[{"model_id":"a","tier":"T1","meta":{"x":1,"\u0078":2}}]',
        ):
            with self.subTest(raw=raw):
                self.check_invalid(raw, "duplicate JSON key")

    def test_non_finite_metadata(self):
        for token in ("NaN", "Infinity", "-Infinity", "1e400"):
            with self.subTest(token=token):
                self.check_invalid(
                    '[{"model_id":"a","tier":"T1","extra":' + token + "}]", "non-finite"
                )

    def test_input_errors_return_diagnostics(self):
        self.assertIn("cannot read", lint_file(self.path)[1][0])
        self.path.write_bytes(b"\xff")
        self.assertIn("UTF-8", lint_file(self.path)[1][0])
        self.check_invalid("[\n  ", "line 2, column")
        self.check_invalid("{}", "JSON array")
        with patch("model_tier_lint.lint.json.load", side_effect=RecursionError):
            self.check_invalid("[]", "parser limits")

    def run_cli(self):
        with (
            redirect_stdout(io.StringIO()) as out,
            redirect_stderr(io.StringIO()) as err,
        ):
            status = main(["lint", str(self.path)])
        self.assertEqual(err.getvalue(), "")
        return status, out.getvalue()

    def test_cli_status_and_diagnostics(self):
        self.assertEqual(self.run_cli()[0], 1)
        self.path.write_text('[{"model_id":"a","tier":"T1"}]', encoding="utf-8")
        self.assertEqual(self.run_cli(), (0, f"VALID: {self.path}\n"))
        for raw in ('[{"model_id":"a","tier":"SYNTHETIC_LABEL"}]', "[SYNTHETIC_LABEL"):
            self.path.write_text(raw, encoding="utf-8")
            status, output = self.run_cli()
            self.assertEqual(status, 1)
            self.assertIn("INVALID:", output)
            self.assertNotIn("SYNTHETIC_LABEL", output)

    def test_cli_escapes_control_characters_in_path(self):
        self.path = self.path.with_name("catalog\nsecond-line.json")
        status, output = self.run_cli()
        self.assertEqual(status, 1)
        self.assertEqual(len(output.splitlines()), 2)
        self.assertIn(r"catalog\nsecond-line.json", output)
