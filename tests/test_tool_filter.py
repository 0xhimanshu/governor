"""Regression tests for Governor's tool-output filter decisions.

Run with: python3 -m unittest discover -s tests -v

The bug these guard against: clean `grep -n` output was compacted because the
unique-content gate had been copy-pasted per branch and one copy carried an
exemption. Compaction keeps only the head and tail of the output, so the
search hits in the middle were dropped. Covered by
`test_every_candidate_branch_respects_unique_content`, which asserts the gate
holds for every branch rather than for one case.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys
import unittest

_SRC = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "governor.py"
_spec = importlib.util.spec_from_file_location("governor_under_test", _SRC)
governor = importlib.util.module_from_spec(_spec)
sys.modules["governor_under_test"] = governor
_spec.loader.exec_module(governor)

THRESHOLD = governor.TOOL_FILTER_THRESHOLD


def snapshot(
    *,
    command: str = "grep -rn needle /repo",
    stdout: str = "",
    stderr: str = "",
    tool_name: str = "Bash",
    exit_code: object = "unknown",
    structured_lines: tuple[str, ...] = (),
    confidence: str = "low",
    payload_kind: str = "text",
) -> "governor.ToolSnapshot":
    raw = stdout + stderr
    return governor.ToolSnapshot(
        tool_name=tool_name,
        tool_label=f"{tool_name}: {command}",
        command=command,
        exit_code=exit_code,
        stdout=stdout,
        stderr=stderr,
        raw_text=raw,
        raw_chars=len(raw),
        raw_tokens_estimate=len(raw) // 4,
        payload_kind=payload_kind,
        confidence=confidence,
        structured_lines=structured_lines,
        duration_ms=12,
    )


def unique_lines(count: int, width: int = 90) -> str:
    """Output where every line differs -- search hits, an API body, a file."""
    return "\n".join(f"/repo/src/module_{i}.py:{i}:def handler_{i}(request):".ljust(width) for i in range(count))


def repetitive_lines(count: int) -> str:
    """Output that is mostly the same line over and over -- real noise."""
    return "\n".join(["DeprecationWarning: pkg_resources is deprecated as an API"] * count)


class ExitCodeSemantics(unittest.TestCase):
    def test_unknown_exit_code_is_not_a_failure(self):
        # "unknown" is the default when a payload carries no exit code. Reading
        # it as a failure made every Bash call look failed.
        for value in ("unknown", "", None, 0, "0", "success", "true"):
            with self.subTest(value=value):
                self.assertFalse(governor.exit_is_failure(value))

    def test_real_failures_still_register(self):
        for value in (1, "1", 2, "failed", "error"):
            with self.subTest(value=value):
                self.assertTrue(governor.exit_is_failure(value))


class ContentGate(unittest.TestCase):
    def test_unique_output_is_not_noise(self):
        self.assertFalse(governor._is_noisy_content(unique_lines(200)))

    def test_repetitive_output_is_noise(self):
        self.assertTrue(governor._is_noisy_content(repetitive_lines(200)))

    def test_short_output_is_never_noise(self):
        self.assertFalse(governor._is_noisy_content(repetitive_lines(5)))


class FilterDecisions(unittest.TestCase):
    def test_clean_search_results_pass_through(self):
        """The reported bug: a clean grep must not be compacted."""
        snap = snapshot(stdout=unique_lines(400))
        self.assertGreaterEqual(snap.raw_chars, THRESHOLD, "fixture must clear the size threshold")
        filtered, reason = governor.should_filter_snapshot(snap)
        self.assertFalse(filtered, f"clean search was compacted (reason={reason})")

    def test_repetitive_output_is_compacted(self):
        filtered, _ = governor.should_filter_snapshot(snapshot(command="pytest -vv", stdout=repetitive_lines(500)))
        self.assertTrue(filtered)

    def test_explicit_failure_is_summarized_regardless_of_content(self):
        snap = snapshot(command="pytest -vv", stdout=unique_lines(400), exit_code=1)
        filtered, reason = governor.should_filter_snapshot(snap, failed=True)
        self.assertTrue(filtered)
        self.assertEqual(reason, "failure-summary")

    def test_small_output_is_left_alone(self):
        filtered, reason = governor.should_filter_snapshot(snapshot(stdout=repetitive_lines(3)))
        self.assertFalse(filtered)
        self.assertEqual(reason, "below-threshold")

    def test_blocklisted_tools_are_never_rewritten(self):
        snap = snapshot(tool_name="Edit", stdout=repetitive_lines(500))
        filtered, reason = governor.should_filter_snapshot(snap)
        self.assertFalse(filtered)
        self.assertEqual(reason, "tool-blocklist")

    def test_every_candidate_branch_respects_unique_content(self):
        """The structural invariant.

        For a step that did not fail, unique content is never compacted --
        whichever candidacy branch claims it. The gate must live in one place:
        it was once copy-pasted per branch, the copies drifted, and the branch
        that lost its check silently compacted clean search results.
        """
        big = unique_lines(600)
        shapes = {
            "very large": snapshot(stdout=unique_lines(2400)),
            "mcp structured payload": snapshot(
                tool_name="mcp__burp__proxy_history",
                stdout=big,
                structured_lines=tuple(f"field_{i}: value" for i in range(12)),
                confidence="high",
            ),
            "structured and large": snapshot(
                stdout=big,
                structured_lines=tuple(f"field_{i}: value" for i in range(12)),
                confidence="high",
            ),
            "large file read": snapshot(command="cat big_file.py", stdout=big),
            "large search": snapshot(command="grep -rn needle /repo", stdout=big),
        }
        for label, snap in shapes.items():
            with self.subTest(shape=label):
                filtered, reason = governor.should_filter_snapshot(snap)
                self.assertFalse(filtered, f"{label} compacted unique content (reason={reason})")
                self.assertTrue(reason.endswith("-unique"), f"{label} gave unexpected reason {reason}")

    def test_failure_bypasses_the_content_gate(self):
        """A failing step is summarized even when its output is all unique.

        A failing test run is the case the content gate gets wrong on its own:
        hundreds of distinct test lines read as unique, so without this the
        clue would never be extracted.
        """
        for label, snap in {
            "non-zero exit code": snapshot(command="pytest -vv", stdout=unique_lines(600), exit_code=1),
            "failure hook": snapshot(command="pytest -vv", stdout=unique_lines(600)),
        }.items():
            with self.subTest(case=label):
                filtered, _ = governor.should_filter_snapshot(snap, failed=(label == "failure hook"))
                self.assertTrue(filtered, f"{label}: failing output was not summarized")


class SummarySignal(unittest.TestCase):
    def test_clean_search_reports_no_failures(self):
        summary = governor.summarize_output(snapshot(stdout=unique_lines(400)))
        self.assertIn("Failure/error lines detected: 0", summary)

    def test_failure_buried_in_noise_is_preserved(self):
        stdout = (
            repetitive_lines(500)
            + "\ntests/test_export.py::test_ssrf FAILED"
            + "\nE   AssertionError: SSRF guard missing for metadata endpoint"
            + "\nTraceback (most recent call last):"
        )
        snap = snapshot(command="pytest -vv", stdout=stdout, exit_code=1)
        filtered, _ = governor.should_filter_snapshot(snap)
        self.assertTrue(filtered, "repetitive failing output should compact")
        summary = governor.summarize_output(snap)
        for clue in ("AssertionError", "test_ssrf", "Traceback", "test_export.py"):
            with self.subTest(clue=clue):
                self.assertIn(clue, summary)

    def test_prose_does_not_count_as_failure(self):
        # "expected"/"received" used to match any prose containing them.
        prose = "\n".join(f"The handler received_at field {i} is expected_value_{i} in the payload" for i in range(60))
        summary = governor.summarize_output(snapshot(command="cat notes.md", stdout=prose))
        self.assertIn("Failure/error lines detected: 0", summary)


if __name__ == "__main__":
    unittest.main()
