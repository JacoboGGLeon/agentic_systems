"""Synthetic stdlib-only selector controls; no SDK/mutmut imports or execution."""

import copy
import hashlib
import importlib.util
from pathlib import Path
import unittest


_SPEC = importlib.util.spec_from_file_location(
    "native221_catalogue", Path(__file__).with_name("native221_catalogue.py")
)
selector = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(selector)


def diff(number, *, context="    sentinel()", offset=1):
    return (
        "--- historical/file.py\n+++ current/file.py\n"
        f"@@ -{offset},3 +{offset},3 @@\n"
        f" {context}\n-    value = {number}\n+    value = None\n     return value\n"
    )


def fixture():
    rows, refs = [], []
    for number in range(1, 223):
        identity = f"agentic_systems._tools.x_tool__mutmut_{number}"
        text = diff(number)
        rows.append({"id": identity, "diff": text})
        refs.append(
            {
                "historical_id": identity,
                "function": selector.family(identity),
                "signature": selector.signature(text),
            }
        )
    return rows, {"format": "native221-reference/1", "rows": refs}


class CatalogueTests(unittest.TestCase):
    def test_unique_222_without_numeric_id_transplant(self):
        rows, ref = fixture()
        for number, row in enumerate(rows, 1001):
            row["id"] = f"agentic_systems._tools.x_tool__mutmut_{number}"
        actual = selector.match(rows, ref)
        self.assertEqual(len(actual), 222)
        self.assertEqual(actual[0]["current_id"], rows[0]["id"])
        self.assertNotEqual(actual[0]["historical_id"], actual[0]["current_id"])
        self.assertTrue(
            all(r["status"] == "UNIQUE_DIFF_MATCH_NOT_VERDICT" for r in actual)
        )
        self.assertEqual(
            actual[0]["diff_sha256"],
            hashlib.sha256(rows[0]["diff"].encode()).hexdigest(),
        )

    def test_crlf_coordinates_paths_are_normalized(self):
        a = diff(1)
        b = diff(1, offset=902).replace("historical/file.py", "other.py")
        b = b.replace("\n", "\r\n")
        self.assertEqual(selector.signature(a), selector.signature(b))

    def test_trailing_space_is_retained_for_multiline_literal_safety(self):
        self.assertNotEqual(
            selector.signature(diff(1)),
            selector.signature(diff(1).replace("sentinel()\n", "sentinel()  \n")),
        )

    def test_ambiguous_not_selected(self):
        rows, ref = fixture()
        rows.append(
            {"id": "agentic_systems._tools.x_tool__mutmut_999", "diff": rows[0]["diff"]}
        )
        result = selector.match(rows, ref)[0]
        self.assertEqual(result["status"], "AMBIGUOUS")
        self.assertIsNone(result["current_id"])
        self.assertIsNone(result["diff_sha256"])

    def test_no_match_retains_all_222(self):
        _, ref = fixture()
        result = selector.match([], ref)
        self.assertEqual(len(result), 222)
        self.assertTrue(all(r["status"] == "NO_MATCH" for r in result))

    def test_context_change_not_inferred(self):
        rows, ref = fixture()
        rows[0]["diff"] = diff(1, context="    different_boundary()")
        self.assertEqual(selector.match(rows, ref)[0]["status"], "NO_MATCH")

    def test_indent_change_not_hidden(self):
        self.assertNotEqual(
            selector.signature(diff(1)),
            selector.signature(diff(1).replace("+    value", "+        value")),
        )

    def test_additional_edit_not_hidden(self):
        text = diff(1).replace("3 +1,3", "3 +1,4") + "+    side_effect()\n"
        self.assertNotEqual(selector.signature(diff(1)), selector.signature(text))

    def test_different_function_or_module_never_matches(self):
        rows, ref = fixture()
        rows[0]["id"] = "agentic_systems._context.x_tool__mutmut_1"
        self.assertEqual(selector.match(rows, ref)[0]["status"], "NO_MATCH")

    def test_duplicate_current_identity_rejected(self):
        rows, ref = fixture()
        rows.append(copy.deepcopy(rows[0]))
        with self.assertRaises(ValueError):
            selector.match(rows, ref)

    def test_reference_token_drift_rejected(self):
        rows, ref = fixture()
        ref["rows"][0]["signature"]["hunks"][0][0][1] = "0" * 64
        with self.assertRaises(ValueError):
            selector.match(rows, ref)

    def test_invalid_reference_count_and_duplicate_rejected(self):
        rows, ref = fixture()
        bad = copy.deepcopy(ref)
        bad["rows"].pop()
        with self.assertRaises(ValueError):
            selector.match(rows, bad)
        ref["rows"][1] = copy.deepcopy(ref["rows"][0])
        with self.assertRaises(ValueError):
            selector.match(rows, ref)

    def test_unsupported_ids_and_malformed_diffs_rejected(self):
        for identity in (
            "tool__mutmut_1",
            "agentic_systems._mcp.x_tool__mutmut_1",
            "agentic_systems._tools.x_tool__mutmut_0",
        ):
            with self.subTest(identity=identity), self.assertRaises(ValueError):
                selector.family(identity)
        for text in (
            None,
            "",
            diff(1).replace("3 +1,3", "4 +1,3"),
            diff(1) + "unexpected\n",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                selector.signature(text)

    def test_only_hashes_of_source_lines_retained(self):
        normalized = selector.signature(diff(1))
        self.assertNotIn("sentinel", repr(normalized))
        for marker, token in normalized["hunks"][0]:
            self.assertIn(marker, " +-\\")
            self.assertEqual(len(token), 64)


if __name__ == "__main__":
    unittest.main()
