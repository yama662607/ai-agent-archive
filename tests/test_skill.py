"""Contract tests for deployed skill paths and executable examples."""

import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "ai-agent-archive-recall"


class SkillTests(unittest.TestCase):
    def test_shared_entry_points(self):
        for client in (".claude", ".agents"):
            with self.subTest(client=client):
                skill = ROOT / client / "skills" / SKILL.name
                self.assertEqual(skill.resolve(), SKILL)
                self.assertTrue((skill / "SKILL.md").is_file())

    def test_cli_examples(self):
        # A valid recipe must be accepted, its plausible but wrong counterpart refused.
        cases = {
            "search-sessions-keyword": (
                'scripts/recall search --terms "worktree cleanup"',
                "deja show worktree",
            ),
            "error-fix-recall": (
                "deja --framed fix 'fatal: not a git repository' --limit 3",
                "deja fix 'fatal: not a git repository' --project lab",
            ),
            "command-recall": (
                "deja --framed how 'swift build' --limit 3",
                "deja how 'swift build' --since 7d",
            ),
            "token-safe-session-show": (
                "python3 -I scripts/recall.py tail a1b2c3d4 --role assistant",
                "deja show a1b2c3d4 --role assistant",
            ),
            "scoped-project-search": (
                "scripts/recall search settings.toml --project sample-app --since 7d",
                "scripts/recall.py search settings.toml --project sample-app-old --since 7d",
            ),
            "session-blame": (
                "deja --framed blame packages/core/index.ts --since 14d",
                "deja blame packages/core/index.ts",
            ),
            "recent-sessions-list": (
                "deja last 5",
                "deja last 50",
            ),
            "cross-agent-handoff": (
                "deja --framed handoff --to codex a1b2c3d4",
                "deja --framed handoff --to codex a1b2c3d4 --exec",
            ),
            "last-flag-order": (
                "deja last 5 --harness antigravity",
                "deja --harness antigravity last 5",
            ),
            "live-antigravity-desktop-latest": (
                "scripts/recall.py tail abcd1234 --harness antigravity --client desktop",
                "scripts/recall.py tail abcd1234 --harness antigravity --client cli",
            ),
            "gemini-cli-literal": (
                '"/path to/recall.py" search SSD --harness gemini --role user',
                "scripts/recall.py search --terms SSD --harness gemini --role user",
            ),
            "copilot-chat": (
                "scripts/recall search 'cache reset' --harness copilot-chat --role user",
                "scripts/recall.py search 'cache reset' --harness copilot --role user",
            ),
            "source-detection": (
                "scripts/recall agents",
                "deja sources",
            ),
            "cursor-secret": (
                "scripts/recall search 'auth retry' --harness cursor",
                "scripts/recall.py search 'auth retry' --harness cursor-old",
            ),
            "pi-family": (
                "scripts/recall search 'retry delay' --harness pi-desktop",
                "scripts/recall.py search 'retry delay' --harness pi",
            ),
            "subagent": (
                "DEJA_INCLUDE_SUBAGENTS=1 scripts/recall search verify --harness claude --role command",
                "DEJA_INCLUDE_SUBAGENTS=1 deja show sub42 --harness claude --role command",
            ),
        }
        data = json.loads((SKILL / "evals/evals.json").read_text(encoding="utf-8"))
        by_id = {case["id"]: case for case in data}
        self.assertEqual(len(data), len(by_id))
        self.assertEqual(set(by_id), set(cases))
        for name, (valid, invalid) in cases.items():
            with self.subTest(name=name):
                rule = by_id[name]
                self.assertTrue(rule["expected_result"].strip())
                pattern = re.compile(rule["expected_command_pattern"])
                forbidden = re.compile(rule.get("forbidden_command_pattern", r"(?!)"))
                self.assertRegex(valid, pattern)
                self.assertNotRegex(valid, forbidden)
                self.assertFalse(pattern.search(invalid) and not forbidden.search(invalid), invalid)
        handoff = by_id["cross-agent-handoff"]
        self.assertNotRegex("deja ctx a1b2c3d4", handoff["expected_command_pattern"])
        self.assertRegex("deja handoff a1b2c3d4 --exec", handoff["forbidden_command_pattern"])
        live = by_id["live-antigravity-desktop-latest"]
        self.assertRegex("cat transcript.jsonl", live["forbidden_command_pattern"])

    def test_incomplete_or_misscoped_recipes(self):
        by_id = {case["id"]: case for case in json.loads((SKILL / "evals/evals.json").read_text())}
        for name, invalid in (
            ("scoped-project-search", "scripts/recall search settings.toml --project sample-app.old --since 7d"),
            ("live-antigravity-desktop-latest", "scripts/recall tail --harness antigravity --client desktop"),
            ("subagent", "DEJA_INCLUDE_SUBAGENTS=1 scripts/recall search --harness claude --role command"),
        ):
            with self.subTest(name=name):
                self.assertNotRegex(invalid, by_id[name]["expected_command_pattern"])

    def test_verify_skill(self):
        canonical = ROOT / ".agents/skills/verify"
        self.assertEqual((ROOT / ".claude/skills/verify").resolve(), canonical)
        self.assertTrue((canonical / "SKILL.md").is_file())
        self.assertTrue((ROOT / "scripts/verify").is_file())

    def test_verify_rejects_invalid_arguments_before_running_tests(self):
        with tempfile.TemporaryDirectory() as folder:
            # A stub prevents a broken validator from recursively running this test.
            stub = Path(folder) / "uv"
            stub.write_text("#!/bin/sh\nexit 93\n")
            stub.chmod(0o700)
            # Invalid paths ending in mise/shims/deja must not select another build.
            mise = Path(folder) / "mise"
            mise.write_text("#!/bin/sh\necho /bin/sh\n")
            mise.chmod(0o700)
            for args in ((folder,), ("/bin/sh", "extra"), ("relative/deja",), ("",),
                         (folder + "/mise/shims/deja",)):
                with self.subTest(args=args):
                    result = subprocess.run(
                        [ROOT / "scripts/verify", *args], env={"HOME": folder, "PATH": folder + ":/usr/bin:/bin"},
                        capture_output=True, timeout=5, check=False,
                    )
                    self.assertIn(result.returncode, (1, 2))
                    self.assertIn(b"scripts/verify", result.stderr)

    def test_main_skill_examples_keep_the_required_scope(self):
        # Test the instructions the agent actually sees as well as the evaluation rules.
        guide = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        examples = re.findall(r"`(scripts/recall\.py [^`\n]+)`", guide)
        rules = {r["id"]: r for r in json.loads((SKILL / "evals/evals.json").read_text())}
        for key in ("live-antigravity-desktop-latest", "token-safe-session-show", "last-flag-order",
                    "gemini-cli-literal", "search-sessions-keyword"):
            with self.subTest(scenario=key):
                rule = rules[key]
                self.assertTrue(any(
                    re.search(rule["expected_command_pattern"], example)
                    and not re.search(rule["forbidden_command_pattern"], example) for example in examples
                ), f"No matching example for {key} in SKILL.md")
