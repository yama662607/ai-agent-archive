"""Small, invented transcripts. Every store contains the same question to catch scope leaks."""

import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

WHEN = "2026-08-20T10:00:00Z"
MILLIS = 1787220000000
QUESTION = "SSDを買いたい。調査対象は [cache] v1.2 と --force"
ANSWER = "保留に決定"
BASE = {
    "claude", "codex", "antigravity", "copilot", "opencode", "gemini", "cursor",
    "qwen", "grok", "copilot-chat", "pi", "aider", "amp", "goose", "continue",
    "cline", "roo", "openclaw", "hermes", "zed",
}
NEW = {"freehand", "pi-desktop", "pi-roam", "zenflow"}


def write(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(body, str):
        text = body
    elif path.suffix == ".jsonl":
        text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in body)
    else:
        text = json.dumps(body, ensure_ascii=False)
    path.write_text(text, encoding="utf-8")
    os.utime(path, (MILLIS / 1000, MILLIS / 1000))


def claude(path, session, turns, stamp=WHEN, project="lab", **metadata):
    write(path, [
        {**metadata, "type": role, "sessionId": session, "timestamp": stamp, "cwd": f"/work/{project}",
         "message": {"role": role, "content": text}}
        for role, text in turns
    ])


def codex(root, session, turns):
    write(root / f"sessions/2026/08/20/rollout-2026-08-20T10-00-00-{session}.jsonl", [
        {"timestamp": WHEN, "type": "session_meta", "payload": {"id": session, "cwd": "/work/lab"}},
        *[{"timestamp": WHEN, "type": "response_item",
           "payload": {"type": "message", "role": role,
                       "content": [{"type": kind, "text": text}]}}
          for (role, text), kind in zip(turns, ("input_text", "output_text"))],
    ])


def seed(home: Path):
    turns = [("user", QUESTION), ("assistant", ANSWER)]
    messages = [{"role": role, "content": [{"type": "text", "text": text}]} for role, text in turns]
    timestamped = [dict(msg, id=str(i), ts=MILLIS) for i, msg in enumerate(messages)]
    claude(home / ".claude/projects/-work-lab/claude-one.jsonl", "claude-one", turns)
    codex(home / ".codex", "codex-one", turns)
    for app, name in (("antigravity", "desktop"), ("antigravity-cli", "cli")):
        write(home / f".gemini/{app}/brain/agy-{name}/.system_generated/logs/transcript.jsonl", [
            {"type": "USER_INPUT", "source": "USER_EXPLICIT", "created_at": WHEN,
             "content": f"<USER_REQUEST>{QUESTION}</USER_REQUEST>"},
            {"type": "PLANNER_RESPONSE", "source": "MODEL", "created_at": WHEN,
             "content": f"{name} {ANSWER}"},
        ])
    write(home / ".gemini/tmp/lab/chats/session-2026-08-20T10-00-gemini.jsonl", [
        {"sessionId": "gemini-one", "startTime": WHEN, "lastUpdated": WHEN},
        {"type": "user", "id": "u", "timestamp": WHEN, "content": QUESTION},
        {"type": "gemini", "id": "a", "timestamp": WHEN, "content": [{"text": ANSWER}]},
    ])
    write(home / ".qwen/projects/-work-lab/chats/qwen-one.jsonl", [
        {"type": role, "sessionId": "qwen-one", "timestamp": WHEN, "cwd": "/work/lab",
         "message": {"role": role, "parts": [{"text": text}]}} for role, text in turns
    ])
    write(home / ".cursor/projects/lab/agent-transcripts/cursor-one.jsonl",
          [{"role": msg["role"], "message": msg} for msg in messages])
    grok = home / ".grok/sessions/work%2Flab/grok-one"
    write(grok / "summary.json", {"info": {"id": "grok-one", "cwd": "/work/lab"}, "created_at": WHEN})
    write(grok / "updates.jsonl", [
        {"timestamp": MILLIS // 1000, "params": {"update": {
            "sessionUpdate": f"{actor}_message_chunk", "content": msg["content"][0]}}}
        for actor, msg in zip(("user", "agent"), messages)
    ])
    for folder, session in (
        (".copilot/session-state", "11001100-0000-4000-8000-000000000001"),
        ("vscode/workspaceStorage/lab/GitHub.copilot-chat/transcripts", "22002200-0000-4000-8000-000000000002"),
    ):
        file = f"{session}/events.jsonl" if folder.startswith(".") else f"{session}.jsonl"
        write(home / folder / file, [
            {"type": "session.start", "timestamp": WHEN, "data": {
                "sessionId": session, "startTime": WHEN, "context": {"cwd": "/work/lab"}}},
            *[{"type": f"{role}.message", "timestamp": WHEN, "data": {"content": text}}
              for role, text in turns],
        ])
    for folder, session in ((".pi/agent/sessions/lab", "pi-one"),
                            (".openclaw/agents/main/sessions", "33003300-0000-4000-8000-000000000003")):
        write(home / folder / f"{session}.jsonl", [
            {"type": "session", "version": 3, "id": session, "timestamp": WHEN, "cwd": "/work/lab"},
            *[{"type": "message", "id": str(i), "timestamp": WHEN, "message": msg}
              for i, msg in enumerate(messages)],
        ])
    write(home / ".aider.chat.history.md", f"# aider chat started at 2026-08-20 10:00:00\n\n#### {QUESTION}\n\n{ANSWER}\n")
    write(home / ".local/share/amp/threads/amp-one.json", {"id": "amp-one", "created": MILLIS, "messages": messages})
    write(home / ".local/share/goose/sessions/20260820_1.jsonl", [
        {"id": "20260820_1", "created_at": WHEN, "working_dir": "/work/lab", "message_count": 2},
        *[dict(msg, created=MILLIS // 1000) for msg in timestamped],
    ])
    write(home / ".continue/sessions/continue-one.json", {
        "sessionId": "continue-one", "workspaceDirectory": "/work/lab",
        "history": [{"message": {"role": role, "content": text}} for role, text in turns],
    })
    write(home / ".cline/data/sessions/cline-one/cline-one.messages.json", {
        "sessionId": "cline-one", "version": 1, "updated_at": WHEN, "messages": timestamped,
    })
    write(home / "roo/tasks/1787220000000/api_conversation_history.json", messages)
    write(home / ".freehand/sessions/freehand-one/transcript.json", {
        "items": [dict(msg, timestamp=WHEN) for msg in messages],
    })
    write(home / ".pi-desktop/sessions/desktop-one.jsonl", [
        {"type": "session", "schema": 2, "sessionId": "desktop-one", "createdAt": WHEN},
        *[{"type": "message", "id": str(i), "createdAt": WHEN, "role": msg["role"],
           "blocks": msg["content"]} for i, msg in enumerate(messages)],
    ])
    with closing(sqlite3.connect(home / "opencode.db")) as db, db:
        db.executescript("""
            CREATE TABLE session(id TEXT PRIMARY KEY, directory TEXT, time_created, time_updated);
            CREATE TABLE message(id TEXT PRIMARY KEY, session_id TEXT, time_created, data TEXT);
            CREATE TABLE part(id TEXT PRIMARY KEY, message_id TEXT, data TEXT);
        """)
        db.execute("INSERT INTO session VALUES ('open-one','/work/lab',?,?)", (MILLIS, MILLIS))
        for i, (role, text) in enumerate(turns):
            db.execute("INSERT INTO message VALUES (?,'open-one',?,?)", (i, MILLIS, json.dumps({"role": role})))
            # The 1.x reader prefilters rows by the compact JSON fragment used by OpenCode.
            part = json.dumps({"type": "text", "text": text}, separators=(",", ":"))
            db.execute("INSERT INTO part VALUES (?,?,?)", (i, i, part))
    with closing(sqlite3.connect(home / "hermes.db")) as db, db:
        db.execute("CREATE TABLE messages(id INTEGER PRIMARY KEY, session_id, role, content, timestamp)")
        for i, (role, text) in enumerate(turns):
            db.execute("INSERT INTO messages VALUES (?,'hermes-one',?,?,?)", (i, role, text, MILLIS / 1000))
    with closing(sqlite3.connect(home / "zed.db")) as db, db:
        db.execute("CREATE TABLE threads(id TEXT PRIMARY KEY,summary,updated_at,data_type,data,parent_id,"
                   "folder_paths,folder_paths_order,created_at)")
        data = {"version": "0.2.0", "updated_at": WHEN, "messages": [
            {"id": i, "role": msg["role"], "segments": msg["content"]} for i, msg in enumerate(messages)
        ]}
        db.execute("INSERT INTO threads VALUES ('zed-one','thread',?,'json',?,NULL,'/work/lab','0',?)",
                   (WHEN, json.dumps(data), WHEN))
    seed_roam(home, messages)
    seed_zenflow(home)
    return {
        "DEJA_PI_ROAM_ROOT": str(home / "pis"), "DEJA_ZENFLOW_DB": str(home / "zenflow.db"),
        "DEJA_COPILOT_CHAT_ROOTS": str(home / "vscode"), "DEJA_ROO_ROOTS": str(home / "roo"),
        "OPENCODE_DB": str(home / "opencode.db"), "DEJA_HERMES_DB": str(home / "hermes.db"),
        "DEJA_ZED_DB": str(home / "zed.db"),
    }


def seed_roam(home, messages):
    path = home / "pis/lab/workers/roam-one/store.sqlite"
    path.parent.mkdir(parents=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE "pi.harness.durable:conversations"
                (id INTEGER PRIMARY KEY,owner_conversation_id,owner_task_id,record,"record$v","$v");
            CREATE TABLE "pi.harness.durable:entries"
                (id INTEGER PRIMARY KEY,conversation_id,commit_seq,record,"record$v","$v");
            INSERT INTO "pi.harness.durable:conversations" VALUES (1,0,0,'{"id":1}',1,1);
        """)
        for i, msg in enumerate(messages, start=2):
            record = {"id": i, "conversationId": 1, "kind": "pi." + msg["role"],
                      "model": [dict(msg, timestamp=MILLIS)]}
            db.execute('INSERT INTO "pi.harness.durable:entries" VALUES (?,1,?,?,1,1)',
                       (i, i - 1, json.dumps(record)))


def seed_zenflow(home):
    with closing(sqlite3.connect(home / "zenflow.db")) as db, db:
        db.executescript("""
            CREATE TABLE projects(id TEXT PRIMARY KEY,git_repo_path);
            CREATE TABLE tasks(id TEXT PRIMARY KEY,title,project_id);
            CREATE TABLE chats(id TEXT PRIMARY KEY,task_id,chat_role,container_ref,created_at);
            CREATE TABLE execution_processes(id TEXT PRIMARY KEY,chat_id,run_reason,executor_action,
                                             created_at,completed_at,status);
            CREATE TABLE execution_process_normalized_logs(execution_id,logs);
            CREATE TABLE executor_sessions(id TEXT PRIMARY KEY,execution_process_id,session_id);
            INSERT INTO projects VALUES ('lab','/work/lab');
            INSERT INTO tasks VALUES ('t','review','lab');
        """)
        db.execute("INSERT INTO chats VALUES ('zen-one','t','main','/work/lab',?)", (WHEN,))
        action = {"typ": {"type": "CodingAgentInitialRequest", "prompt": QUESTION}}
        db.execute("INSERT INTO execution_processes VALUES ('e','zen-one','codingagent',?,?,?,'completed')",
                   (json.dumps(action), WHEN, WHEN))
        event = {"timestamp": WHEN, "entry_type": {"type": "assistant_message"}, "content": ANSWER}
        patch = [{"op": "add", "path": "/entries/0", "value": {"type": "NORMALIZED_ENTRY", "content": event}}]
        db.execute("INSERT INTO execution_process_normalized_logs VALUES ('e',?)", (json.dumps(patch),))


def command_history(directory, stamp):
    # Inert transcript data. A tool result must refer to the matching call to record its outcome.
    def use(call_id, name, **payload):
        return "assistant", [{"type": "tool_use", "id": call_id, "name": name, "input": payload}]

    def result(call_id, output, failed=False):
        return "user", [{"type": "tool_result", "tool_use_id": call_id, "is_error": failed, "content": output}]

    claude(directory / "tools-fixture.jsonl", "tools-fixture", [
        ("user", "Investigate the worktree cleanup"),
        use("cmd1", "Bash", command="bun run build"),
        result("cmd1", "Error: Cannot find module 'agent-tools'", failed=True),
        use("cmd2", "Bash", command="bun add agent-tools"),
        result("cmd2", "Resolved dependencies"),
        use("cmd3", "Edit", file_path="/work/lab/packages/core/index.ts",
            old_string="export const ok = false", new_string="export const ok = true"),
        use("cmd4", "Bash", command="swift build --configuration release"),
        ("assistant", "worktree cleanup completed"),
    ], stamp)
