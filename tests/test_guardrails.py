"""Failures hard to arrange reliably with a running CLI. Other tests use the real binary."""

import importlib.util
import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("recall", ROOT / "ai-agent-archive-recall/scripts/recall.py")
recall = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(recall)


class GuardrailTests(unittest.TestCase):
    def test_command_credentials_are_masked_before_clipping(self):
        # Native deja also filters some credentials. Do not rely on a particular upstream masker.
        for option in ("--token", "--password", "--api-key", "--access-token", "--client-secret"):
            with self.subTest(option=option):
                self.assertEqual(recall.excerpt(f"tool {option} example-dummy", 20), "[REDACTED_SECRET]")
        self.assertEqual(recall.excerpt("token budget"), "token budget")

    def test_unknown_schema_and_failed_process_do_not_echo_their_content(self):
        for code in (0, 1):
            with self.subTest(code=code):
                response = subprocess.CompletedProcess([], code, b'{"schema_version":7,"id":"private"}', b"private")
                with (patch.object(recall.subprocess, "run", return_value=response),
                      self.assertRaises(recall.RecallError) as error):
                    recall.read("last", "1")
                self.assertNotIn("private", str(error.exception))

    def test_timeout_does_not_echo_input(self):
        timeout = subprocess.TimeoutExpired(["deja", "search", "private"], timeout=120)
        with (patch.object(recall.subprocess, "run", side_effect=timeout),
              self.assertRaises(recall.RecallError) as error):
            recall.read("search", "private")
        self.assertNotIn("private", str(error.exception))

    def test_offline_settings_apply_to_the_child_process(self):
        result = subprocess.CompletedProcess([], 0, json.dumps({"schema_version": 2}).encode(), b"")
        overrides = {"DEJA_HERMES_PG_DSN": "test-only", "DEJA_OFFLINE": "0", "DEJA_EMBED": "on"}
        with patch.dict(recall.os.environ, overrides), patch.object(recall.subprocess, "run", return_value=result) as run:
            recall.read("last", "1")
            env = run.call_args.kwargs["env"]
            self.assertEqual(env["DEJA_OFFLINE"], "1")
            self.assertEqual(env["DEJA_EMBED"], "off")
            self.assertNotIn("DEJA_HERMES_PG_DSN", env)
            self.assertEqual(recall.os.environ["DEJA_HERMES_PG_DSN"], "test-only")
