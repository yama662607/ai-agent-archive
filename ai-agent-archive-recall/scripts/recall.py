#!/usr/bin/env -S python3 -I
"""Bounded local session recall. Delegate all source reading and policy decisions to deja."""

import argparse
import json
import os
import re
import subprocess
from pathlib import Path

# Drop the entire excerpt before shortening it. A clipped assignment could lose its key.
SENSITIVE = re.compile(
    r"""(?ix)
    (?:password|passphrase|passwd|secret|token|api[\s_-]?key|authorization|cookie
       |パスワード|パスフレーズ|トークン|認証キー|apiキー)["']?\s*[:=：]
    | --(?:[\w]+-)*(?:token|password|passwd|passphrase|api[-_]?key|secret)\s+\S+
    | \bbearer\s+\S+ | ://[^/\s]+:[^/\s]+@ | -----BEGIN[^-]*PRIVATE\sKEY
    | \b(?:sk-|gh[pousr]_|github_pat_|xox[baprs]-)[\w-]{10,}
    """
)
STALE = re.compile(
    r"answering from|refreshing in the background|automatic indexing is off|"
    r"first index build has not finished|newer sessions may be missing|skipped .*line", re.IGNORECASE
)


class RecallError(Exception):
    pass


def excerpt(value, limit=240):
    if SENSITIVE.search(value):
        return "[REDACTED_SECRET]"
    value = " ".join(value.split())
    return value if len(value) <= limit else value[:limit - 1] + "…"


def read(action, *args):
    env = dict(os.environ, DEJA_OFFLINE="1", DEJA_EMBED="off", DEJA_EMBED_OFF="1")
    env.pop("DEJA_HERMES_PG_DSN", None)
    try:
        result = subprocess.run(
            ["deja", action, "--json", *args],
            env=env, stdin=subprocess.DEVNULL, capture_output=True, check=False, timeout=120,
        )
    except FileNotFoundError:
        raise RecallError("deja が見つかりません。インストール状況を確認してください。") from None
    except subprocess.TimeoutExpired:
        raise RecallError("deja がタイムアウトしました。索引の更新中は並行起動を避けてください。") from None
    # stderr can include query text, full paths and excerpts. Only relay known conditions.
    notice = result.stderr.decode("utf-8", errors="replace")
    if re.search(r"^deja: warning the trust policy at ", notice, re.MULTILINE):
        raise RecallError("公開ポリシーを正しく適用できないため表示を中止しました。")
    if result.returncode:
        if "automatic indexing is off" in notice:
            raise RecallError("自動更新が無効で、利用できる索引がありません。設定は変更していません。")
        if "not a harness" in notice:
            raise RecallError("この版では不明な検索先です。agents で利用可能な名前を確認してください。")
        if re.search(r"^deja: the trust policy hides [1-9]", notice, re.MULTILINE):
            raise RecallError("ポリシーにより非開示です。元ファイルからの取得も行わないでください。")
        if action == "show":
            raise RecallError("セッションを特定できません。完全な ID と --harness を確認してください。")
        raise RecallError(f"deja {action} が失敗しました (exit {result.returncode})。deja help {action} を確認してください。")
    data = json.loads(result.stdout)
    if data.get("schema_version") != 2:
        raise RecallError("未対応の deja JSON 形式です。CLI の版を確認してください。")
    if "this index holds no" in notice:
        data["role_unavailable"] = True
    if STALE.search(notice):
        data["possibly_stale"] = True
    return data


def select(data, *keys):
    return {key: data[key] for key in keys if key in data}


def agents(_args):
    data = read("doctor", "--offline", "--all")
    stores = {s["name"]: s for s in data["stores"] if s["name"] != "deja"}
    policy = data["policy"]
    if policy["state"] not in ("active", "default") or policy.get("ignored"):
        raise RecallError("公開ポリシーを正しく適用できないため表示を中止しました。")
    withheld = policy["activations"]["search"]["withheld"]
    if withheld:
        return {"supported": sorted(stores), "policy_withheld": withheld}
    return {
        "supported": sorted(stores),
        "indexed": {key: s["indexed_sessions"] for key, s in stores.items() if s.get("indexed_sessions")},
        "unindexed": {key: s["state"] for key, s in stores.items() if s.get("files") and not s.get("indexed_sessions")},
    }


def identity(session):
    row = {"harness": session["harness"], "id": session["id"], "updated": session["updated"]}
    row.update(select(session, "parent", "kind"))
    origin = session.get("source", {}).get("origin")
    if origin in ("local", "imported"):
        row["origin"] = origin
    if session["harness"] == "codex" and origin == "local" and session.get("path"):
        row["store"] = codex_store(Path(session["path"]))
    if session.get("project"):
        row["project"] = excerpt(session["project"], 100)
    if client := client_name(session):
        row["client"] = client
    return row


def codex_store(path):
    home = Path.home()
    primary = os.environ.get("DEJA_CODEX_ROOT") or os.environ.get("CODEX_HOME") or home / ".codex"
    xcode = os.environ.get("DEJA_XCODE_CODEX_ROOT") or home / "Library/Developer/Xcode/CodingAssistant/codex"
    if path.is_relative_to(primary):
        return "codex-home"
    if path.is_relative_to(xcode):
        return "xcode"
    return "other"


def client_name(session):
    if session["harness"] == "antigravity":
        parts = Path(session.get("path", "")).parts
        if "antigravity-cli" in parts:
            return "cli"
        if "antigravity" in parts:
            return "desktop"
    return None


def filters(args):
    return [part for key in ("harness", "project", "since", "role", "session")
            if (value := getattr(args, key, None)) for part in ("--" + key, value)]


def matches_scope(session, args):
    if args.client and client_name(session) != args.client:
        return False
    project = args.project
    if not project:
        return True
    # Older versions match substrings, including "lab-old" and "mylab".
    name = session.get("project", "").replace("\\", "/").strip("/").casefold()
    wanted = project.replace("\\", "/").strip("/").casefold()
    return bool(wanted) and (name == wanted or name.endswith("/" + wanted))


def candidate_limit(args):
    # Leave room for prefix matches we will discard, without ever asking for --all.
    return max(20, args.limit * 2) if args.project or args.client or getattr(args, "session", None) else args.limit


def recent(args):
    limit = candidate_limit(args)
    data = read("last", str(limit), *filters(args))
    out = select(data, "policy_withheld", "possibly_stale", "role_unavailable")
    rows = []
    for session in data["sessions"]:
        if not matches_scope(session, args):
            continue
        row = identity(session)
        if not args.role:
            row["title"] = excerpt(session.get("title", ""), 120)
        rows.append(row)
    if (args.project or args.client) and len(data["sessions"]) == limit:
        out["capped"] = True
    return dict(out, sessions=rows[:args.limit])


def has_index():
    base = Path(os.environ.get("XDG_CACHE_HOME", ""))
    if not base.is_absolute():
        base = Path.home() / ".cache"
    index = Path(os.environ.get("DEJA_INDEX_DIR") or base / "deja/index.db")
    return (index / "manifest.gob").is_file()


def search(args):
    query = args.query
    if args.terms and query.startswith("-"):
        raise RecallError("ハイフンから始まる検索語は --terms を外して -- の後に指定してください。")

    initial = {}
    if args.session:
        # Search alone accepts ambiguous prefixes, even with --limit 1.
        scope = ["--harness", args.harness] if args.harness else []
        initial = read("show", args.session, *scope, "--limit", "1")
        args.harness = initial["session"]["harness"]
        args.session = initial["session"]["id"]
    elif args.harness and not has_index():
        # In 0.25–0.27 a first "search --harness" can mark other stores as read
        # without indexing them. A bounded last uses the normal multi-store loader.
        initial = read("last", "1", "--harness", args.harness)

    flags = ["--no-embed", "--limit", str(candidate_limit(args)), *filters(args)]
    if not args.terms:
        # Go regexp quoting, including queries containing the end-of-quote marker itself.
        flags.append("--re")
        query = r"\Q" + query.replace(r"\E", r"\E\\E\Q") + r"\E"
    data = read("search", *flags, "--", query)
    out = select(data, "tier", "capped", "policy_withheld", "possibly_stale", "role_unavailable")
    if initial.get("possibly_stale"):
        out["possibly_stale"] = True
    if not (args.session or args.project or args.client):
        out.update(select(data, "total", "strict", "total_estimated"))
    out["hits"] = []
    for hit in data["hits"]:
        session = hit["session"]
        if args.session and (session["id"], session["harness"]) != (args.session, args.harness):
            continue
        if not matches_scope(session, args):
            continue
        if len(out["hits"]) == args.limit:
            out["capped"] = True
            break
        row = identity(session)
        row.update(select(hit, "tier", "strict", "superseded", "lifecycle", "lifecycle_at"))
        row["snippets"] = [excerpt(s) for s in (hit.get("snippets") or [])[:2]]
        if not args.terms:
            times = [m["time"] for m in session.get("messages") or []
                     if m.get("time") and (not args.role or m.get("role") == args.role)
                     and args.query.casefold() in m.get("text", "").casefold()]
            if times:
                row["matched_at"] = times[:2]
        out["hits"].append(row)
    return out


def tail(args):
    def page(session_id, harness, offset, limit):
        scope = ["--harness", harness] if harness else []
        return read("show", session_id, *scope, "--limit", str(limit), "--offset", str(offset))

    data = page(args.id, args.harness, 0, 1)
    first = data["session"]
    total = data["window"]["total"]
    stale = data.get("possibly_stale", False)
    if total > 1:
        data = page(first["id"], first["harness"], max(0, total - args.limit), args.limit)
    session, window = data["session"], data["window"]
    if (session["id"], session["harness"]) != (first["id"], first["harness"]):
        raise RecallError("取得中にセッションが変わりました。完全な ID と --harness を確認してください。")
    if args.client and client_name(session) != args.client:
        raise RecallError("指定された Antigravity クライアントのセッションと確認できません。")
    out = identity(session)
    out.update(select(window, "total", "offset"))
    if stale or data.get("possibly_stale") or window["total"] != total:
        out["possibly_stale"] = True
    messages = session.get("messages") or []
    if messages:
        out["last_role"] = messages[-1]["role"]
    roles = (args.role,) if args.role else ("user", "assistant")
    out["messages"] = [
        {**select(m, "role", "time"), "text": excerpt(m.get("text", ""), 600)}
        for m in messages if m["role"] in roles
    ]
    return out


def nonempty(value):
    if not value.strip() or value.startswith("-"):
        raise argparse.ArgumentTypeError("use a nonempty filter or ID without a leading dash")
    return value


def project_label(value):
    # Different absolute directories can share a single truncated project label in the index.
    if re.match(r"^(?:[a-zA-Z]:)?[/\\]|^~[/\\]", value):
        raise argparse.ArgumentTypeError("絶対パスは区別できません。last の project 表示名を指定してください。")
    return nonempty(value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("agents", help="available readers and index coverage, without store paths")
    for name, help_text in (
        ("search", "find a literal substring, or use --terms for ranked keywords"),
        ("last", "list sessions by update time"),
        ("tail", "read the last N messages, retaining only the requested roles"),
    ):
        cmd = actions.add_parser(name, help=help_text)
        cmd.add_argument("--harness", type=nonempty, help="reader ID from agents")
        cmd.add_argument("--client", choices=("desktop", "cli"), help="only with --harness antigravity")
        cmd.add_argument("--limit", type=int, choices=range(1, 21), default=5, metavar="1..20")
        if name == "tail":
            cmd.add_argument("id", type=nonempty, help="session ID or unique prefix")
            cmd.add_argument("--role", choices=("user", "assistant"))
        else:
            cmd.add_argument("--project", type=project_label)
            cmd.add_argument("--since", type=nonempty)
            cmd.add_argument("--role", choices=("user", "assistant", "command", "tool", "edit", "files", "summary"))
        if name == "search":
            cmd.add_argument("query")
            cmd.add_argument("--session", type=nonempty)
            cmd.add_argument("--terms", action="store_true")
    args = parser.parse_args()
    if getattr(args, "client", None) and args.harness != "antigravity":
        parser.error("--client requires --harness antigravity")
    if args.action == "search" and not args.query.strip():
        parser.error("search requires a nonempty query")
    try:
        data = {"agents": agents, "search": search, "last": recent, "tail": tail}[args.action](args)
    except RecallError as exc:
        parser.error(str(exc))
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        parser.error("deja の出力または実行環境を確認してください。履歴の内容は表示しません。")
    if args.action != "agents" and os.environ.get("DEJA_INCLUDE_SUBAGENTS") == "1":
        data["subagent_index_may_be_partial"] = True
    print(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
