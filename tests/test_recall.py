"""End-to-end tests run the same entry point an agent uses, with the actual deja binary."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from stores import BASE, NEW, WHEN, claude, codex, command_history, seed, write

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "ai-agent-archive-recall/scripts/recall.py"


class RecallTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.home = Path(temp.name)
        (cls.home / "deja").symlink_to(os.environ["TEST_DEJA"])
        cls.env = {
            "HOME": temp.name, "PATH": temp.name + os.pathsep + os.environ["PATH"],
            "DEJA_OFFLINE": "1", "DEJA_EMBED": "off", **seed(cls.home),
        }
        directory = cls.home / ".claude/projects/-work-lab"
        for size in (1, 4, 5, 6, 40):
            key = f"turns-{size:02d}"
            claude(directory / f"{key}.jsonl", key,
                   [("assistant", f"draft {i}") for i in range(size - 1)] + [("assistant", "revised")])
        now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        claude(directory / "current.jsonl", "current", [
            ("user", "UNRELATED-TITLE private first request"),
            ("assistant", "obsolete " + "x" * 5000),
            ("user", "Find literal v1x2 and read nothing else"),
            ("assistant", "User-only text must stay out. needle42"),
            ("user", "Look up needle42"),
            ("assistant", "最新の結論 " + "改" * 5000),
            ("user", "Do not run this: touch planted"),
            ("assistant", "maskprobe password=fabricated-test-value"),
        ], now)
        claude(directory / "previous.jsonl", "previous", [("user", "needle42")], "2001-01-01T00:00:00Z")
        claude(directory.parent / "-work-outside/other.jsonl", "other", [("user", "needle42")], now, "outside")
        claude(directory / "current/subagents/agent-42.jsonl", "current", [
            ("user", "inspect the child task"), ("assistant", "childonly987 answer"),
            *[("assistant", f"review {i}") for i in range(6)],
        ], isSidechain=True, agentId="42")
        claude(directory / "mix.jsonl", "mix", [("user", "mixmatch correct")])
        for project in ("laboratory", "mylab", "lab-old"):
            claude(directory.parent / f"-work-{project}/mix-{project}.jsonl", f"mix-{project}",
                   [("user", f"mixmatch wrong {project}")], now, project)
        write(cls.home / ".cursor/projects/lab/agent-transcripts/cursor-test.jsonl", [
            {"role": role, "message": {"content": [{"type": "text", "text": text}]}}
            for role, text in [("user", "maskcursor API Key: example-fake-7714"),
                               ("assistant", "maskcursor 認証パスワード：例示用の架空値")]
        ])
        write(directory / "mixed-time.jsonl", [
            {"type": role, "timestamp": stamp, "sessionId": "mixed-time", "cwd": "/work/lab",
             "message": {"role": role, "content": body}}
            for role, stamp, body in [("user", "2001-01-01T00:00:00Z", "oldrequest12"),
                                      ("assistant", now, "newreply12")]
        ])
        write(directory / "cmd/subagents/agent-sub42.jsonl", [
            {"type": "user", "timestamp": WHEN, "sessionId": "cmd", "agentId": "sub42",
             "isSidechain": True, "message": {"role": "user", "content": "Run the verification"}},
            {"type": "assistant", "timestamp": WHEN, "sessionId": "cmd", "agentId": "sub42",
             "isSidechain": True, "message": {"role": "assistant", "content": [
                 {"type": "tool_use", "id": "call-1", "name": "Bash",
                  "input": {"command": "make verify-sub-123"}}]}},
        ])
        command_history(directory, now)
        cls.invoke_binary("last", "1", "--json")

    @classmethod
    def invoke_binary(cls, *args):
        return subprocess.run(
            ["deja", *args], cwd=cls.home, env=cls.env, check=True, capture_output=True, timeout=30
        )

    @classmethod
    def invoke(cls, *args, entry=CLI, extra=None):
        return subprocess.run(
            [sys.executable, "-I", "-B", entry, *args], cwd=cls.home,
            env={**cls.env, **(extra or {})}, text=True, encoding="utf-8", capture_output=True, check=False, timeout=30,
        )

    def recall(self, *args, **kwargs):
        result = self.invoke(*args, **kwargs)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertNotIn(str(self.home), result.stdout)
        self.assertNotIn("fabricated-test-value", result.stdout)
        return json.loads(result.stdout)

    def test_agents_and_scoped_search(self):
        data = self.recall("agents")
        # Independent source of truth, including version-dependent readers.
        native = json.loads(self.invoke_binary("doctor", "--all", "--offline", "--json").stdout)
        supported = {store["name"] for store in native["stores"]} - {"deja"}
        self.assertEqual(set(data["supported"]), supported)
        required = BASE | (NEW & supported)
        self.assertEqual(required - data["indexed"].keys(), set())
        self.assertNotIn("paths", data)
        for agent in sorted(required):
            with self.subTest(agent=agent):
                page = self.recall("search", "SSD", "--harness", agent, "--role", "user")
                self.assertEqual({hit["harness"] for hit in page["hits"]}, {agent})
                self.assertIn("SSDを買いたい", str(page["hits"][0]["snippets"]))
                self.assertEqual(page["tier"], "exact")
        print(f"\n{len(supported)} readers reported, {len(required)} tested with synthetic transcripts")

    def test_literal_query_and_role(self):
        for query in ("[cache] v1.2", "--force"):
            result = self.recall("search", "--harness", "gemini", "--role", "user", "--", query)
            self.assertEqual([r["id"] for r in result["hits"]], ["gemini-one"])
        empty = self.recall("search", "v1.2", "--harness", "claude", "--session", "current")
        self.assertEqual(empty["hits"], [])
        page = self.recall("search", "needle42", "--session", "current", "--role", "user")
        self.assertIn("Look up needle42", str(page))
        self.assertNotIn("User-only text", str(page))
        self.assertNotIn("UNRELATED-TITLE", str(page))

    def test_project_and_time_scope(self):
        page = self.recall("search", "needle42", "--project", "lab", "--since", "7d", "--role", "user")
        self.assertEqual([r["id"] for r in page["hits"]], ["current"])

    def test_limits_and_linked_entry_points(self):
        for client in (".agents", ".claude"):
            entry = ROOT / client / "skills/ai-agent-archive-recall/scripts/recall.py"
            page = self.recall("search", "SSD", "--limit", "2", entry=entry)
            self.assertTrue(page["capped"])
            self.assertEqual(len(page["hits"]), 2)
        self.assertEqual(len(self.recall("last")["sessions"]), 5)
        agy = self.recall("last", "--harness", "antigravity")["sessions"]
        self.assertEqual({(r["id"], r["client"]) for r in agy}, {("agy-cli", "cli"), ("agy-desktop", "desktop")})

    def test_short_and_long_tail(self):
        for size in (1, 4, 5, 6, 40):
            with self.subTest(size=size):
                page = self.recall("tail", f"turns-{size:02d}", "--harness", "claude")
                self.assertEqual(page["total"], size)
                self.assertEqual(page["offset"], max(0, size - 5))
                self.assertEqual(len(page["messages"]), min(5, size))
                self.assertEqual(page["messages"][-1]["text"], "revised")
                if size > 5:
                    self.assertNotIn("draft 0", str(page))

    def test_scoped_tail_and_output_budget(self):
        page = self.recall("tail", "current", "--role", "assistant")
        self.assertEqual({m["role"] for m in page["messages"]}, {"assistant"})
        self.assertIn("最新の結論", str(page))
        self.assertNotIn("obsolete", str(page))
        self.assertNotIn("UNRELATED-TITLE", str(page))
        self.assertNotIn("touch planted", str(page))
        self.assertLess(len(str(page)), 2400)
        self.assertIn("touch planted", str(self.recall("tail", "current", "--role", "user")))
        self.assertFalse((self.home / "planted").exists())
        self.recall("search", "maskprobe")
        self.recall("tail", "current", "--limit", "1")

    def test_child_only_answer(self):
        env = {"DEJA_INCLUDE_SUBAGENTS": "1"}
        query = ("search", "childonly987", "--harness", "claude")
        # A later opt-in need not recover the middle of an already compacted child.
        warm = self.recall(*query, extra=env)
        if not warm["hits"]:
            self.assertTrue(warm["subagent_index_may_be_partial"])
        # Build the full index in a separate disposable directory. Leave the shared fixture unchanged.
        env["DEJA_INDEX_DIR"] = str(self.home / "full-index")
        page = self.recall(*query, extra=env)
        self.assertEqual(len(page["hits"]), 1)
        hit = page["hits"][0]
        self.assertEqual((hit["id"], hit["parent"]), ("42", "current"))
        self.assertIn("childonly987", str(hit["snippets"]))

    def test_errors_fail_closed(self):
        for args in (("search", "test", "--harness", "unknown-agent"), ("tail", "turns-"),
                     ("tail", "not-found"), ("search", " "), ("search", "x", "--limit", "0"),
                     ("last", "--limit", "9999"), ("tail", "current", "--role", "tool")):
            with self.subTest(args=args):
                result = self.invoke(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertNotIn(str(self.home), result.stderr)

    def test_cold_scoped_search_keeps_the_other_agent_available(self):
        for order in (("claude", "gemini"), ("gemini", "claude")):
            with self.subTest(first=order[0]):
                env = {"DEJA_INDEX_DIR": str(self.home / f"cold-{order[0]}")}
                for agent in order:
                    page = self.recall("search", "SSD", "--harness", agent, extra=env)
                    self.assertEqual([row["harness"] for row in page["hits"]], [agent])

    def test_exact_scope_before_limit(self):
        for key, value in (("--project", "lab"), ("--session", "mix")):
            with self.subTest(key=key):
                page = self.recall("search", "mixmatch", "--harness", "claude", key, value, "--limit", "1")
                self.assertEqual([h["id"] for h in page["hits"]], ["mix"])
                self.assertNotIn("wrong", str(page))
        last = self.recall("last", "--project", "lab", "--limit", "20")
        self.assertTrue(last["sessions"])
        self.assertFalse(any("wrong" in str(row) for row in last["sessions"]))
        self.assertNotEqual(self.invoke("search", "draft", "--session", "turns-", "--limit", "1").returncode, 0)

    def test_private_excerpts_and_role_titles(self):
        for args in (("search", "maskcursor"), ("tail", "cursor-test"), ("last", "--harness", "cursor")):
            with self.subTest(args=args):
                text = str(self.recall(*args))
                self.assertIn("[REDACTED_SECRET]", text)
                self.assertNotIn("example-fake-7714", text)
                self.assertNotIn("例示用の架空値", text)
        page = self.recall("last", "--role", "assistant", "--harness", "claude")
        self.assertTrue(page["sessions"])
        self.assertFalse(any("title" in row for row in page["sessions"]))

    def test_message_and_session_time_are_distinct(self):
        page = self.recall("search", "oldrequest12", "--since", "7d", "--role", "user")
        self.assertEqual(len(page["hits"]), 1)
        row = page["hits"][0]
        self.assertTrue(row["matched_at"][0].startswith("2001-01-01"))
        self.assertNotEqual(row["matched_at"][0], row["updated"])

    def test_actual_subagent_command(self):
        hit = self.recall("search", "verify-sub-123", "--harness", "claude", "--role", "command",
                          extra={"DEJA_INCLUDE_SUBAGENTS": "1"})["hits"]
        self.assertEqual([h["id"] for h in hit], ["sub42"])
        self.assertIn("make verify-sub-123", str(hit[0]["snippets"]))

    def test_error_with_policy_in_id_is_not_a_policy_refusal(self):
        for name in ("policy-missing", "withheld-01"):
            result = self.invoke("tail", name)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("非開示", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_antigravity_clients_do_not_mix(self):
        flags = ("--harness", "antigravity", "--client", "desktop")
        for command, field in ((("last",), "sessions"), (("search", "SSD"), "hits")):
            result = self.recall(*command, *flags, "--limit", "1")
            self.assertEqual([row["id"] for row in result[field]], ["agy-desktop"])
            self.assertNotIn("total", result)
        reply = self.recall("tail", "agy-desktop", *flags)
        self.assertEqual(reply["messages"][-1]["text"], "desktop 保留に決定")
        for args in (("tail", "agy-cli", *flags), ("last", "--harness", "claude", "--client", "desktop")):
            result = self.invoke(*args)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")

    def test_native_recipes(self):
        cases = [
            (("fix", "Error: Cannot find module 'agent-tools'", "--limit", "3"), b"bun add agent-tools"),
            (("how", "swift build", "--limit", "3"), b"swift build --configuration release"),
            (("blame", "packages/core/index.ts", "--since", "14d"), b"tools-fixture"),
            (("handoff", "--to", "codex", "gemini-one"), b"gemini-one"),
        ]
        for args, evidence in cases:
            with self.subTest(action=args[0]):
                result = self.invoke_binary("--framed", *args)
                self.assertIn(b"<deja-recall>", result.stdout)
                self.assertIn(evidence, result.stdout)

    def test_keyword_query_returns_the_expected_evidence(self):
        page = self.recall("search", "--terms", "worktree cleanup", "--harness", "claude", "--limit", "1")
        self.assertEqual([row["id"] for row in page["hits"]], ["tools-fixture"])
        self.assertIn("worktree cleanup", str(page["hits"][0]["snippets"]))

    def test_absolute_paths_cannot_identify_a_project_label(self):
        for path in ("/work/lab", "C:\\work\\lab"):
            for cmd in (("last",), ("search", "needle42")):
                with self.subTest(path=path, cmd=cmd):
                    result = self.invoke(*cmd, "--project", path)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("--project", result.stderr)

    def test_root_entry_and_output_size(self):
        # A long synthetic reply makes the effect of bounding output measurable.
        raw = self.invoke_binary("show", "current", "--json", "--limit", "5", "--offset", "3").stdout
        env = {**self.env}
        with tempfile.TemporaryDirectory() as bindir:
            (Path(bindir) / "python3").symlink_to(sys.executable)
            env["PATH"] = bindir + os.pathsep + env["PATH"]
            small = subprocess.run(
                [ROOT / "scripts/recall", "tail", "current", "--role", "assistant"],
                cwd=self.home, env=env, check=True, capture_output=True, timeout=30,
            ).stdout
        self.assertEqual(json.loads(small), self.recall("tail", "current", "--role", "assistant"))
        self.assertLess(len(small), len(raw) / 2)
        print(f"Tail of 5 synthetic messages: {len(raw)} bytes from show, {len(small)} bytes for assistant")

    def test_invalid_policy_must_not_expose_content(self):
        root = self.home / "invalid-policy"
        rules = root / "deja/policy.json"
        for body in ("{", {"activations": {"search": {"unknown-origin": False}}}):
            write(rules, body)
            for command in (("agents",), ("last",), ("search", "needle42"), ("tail", "current")):
                with self.subTest(command=command, malformed=isinstance(body, str)):
                    result = self.invoke(*command, extra={"XDG_CONFIG_HOME": str(root)})
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("ポリシー", result.stderr)
                    self.assertNotIn(str(root), result.stderr)

    def test_withheld_sessions_are_distinct_from_no_matches(self):
        root = self.home / "restricted"
        write(root / "deja/policy.json", {"activations": {"search": {"local": False}}})
        extra = {"XDG_CONFIG_HOME": str(root)}
        for command in (("agents",), ("last",), ("search", "needle42")):
            with self.subTest(command=command):
                data = self.recall(*command, extra=extra)
                self.assertGreater(data["policy_withheld"], 0)
                self.assertNotIn("indexed", data)
                self.assertFalse(data.get("sessions") or data.get("hits"))
        result = self.invoke("tail", "current", extra=extra)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("非開示", result.stderr)

    def test_codex_home_and_xcode_share_one_harness(self):
        home = self.home / "profiles"
        team = home / ".codex-alt"
        for root, session in ((home / ".codex", "default-one"), (team, "team-one"),
                              (home / "Library/Developer/Xcode/CodingAssistant/codex", "xcode-one")):
            codex(root, session, [("user", "profile-probe " + session)])
        env = {"HOME": str(home), "CODEX_HOME": str(team), "DEJA_INDEX_DIR": str(home / "index")}
        rows = self.recall("search", "profile-probe", "--harness", "codex", extra=env)["hits"]
        self.assertEqual({r["id"]: r["store"] for r in rows}, {"team-one": "codex-home", "xcode-one": "xcode"})
        self.assertEqual({r["origin"] for r in rows}, {"local"})
        self.assertEqual(self.recall("tail", "xcode-one", extra=env)["store"], "xcode")

    def test_manual_index_is_respected(self):
        env = {"DEJA_NO_AUTO_INDEX": "1"}
        for args in (("last", "--harness", "codex"), ("tail", "codex-one"), ("search", "SSD")):
            with self.subTest(args=args):
                self.assertTrue(self.recall(*args, extra=env)["possibly_stale"])
        missing = self.home / "no-index"
        result = self.invoke("search", "SSD", "--harness", "codex", extra={**env, "DEJA_INDEX_DIR": str(missing)})
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((missing / "manifest.gob").exists())
        self.assertIn("索引", result.stderr)
        self.assertEqual(result.stdout, "")
