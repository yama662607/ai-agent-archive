# 検索先と対応する履歴

`scripts/recall.py agents` で、その端末の `deja` が扱える ID を確認する。
`--harness` には表示された ID をそのまま渡す。未対応なら版の違いを示し、別の製品に読み替えない。

| 出力 | 読み方 |
| --- | --- |
| `supported` | この版に読み取り機能がある。アプリのインストールや履歴の存在は未確認 |
| `indexed` | 1 件以上索引に入った検索先とセッション数。現在の全件数とは限らない |
| `unindexed` | ファイルを検出し、索引が 0 件の検索先とその状態。0 件の理由は状態を確認する |
| `policy_withheld` | 一部が非開示のため、保存先ごとの件数は返さない |

`agents` の集計から `deja` 自身のメモを除いている。以下は 2026-12-31 JST に
合成したローカル記録で検索まで確認した範囲。パスは保存形式の識別用で、原本を開く手順ではない。

## 3 版に共通する 20 の検索先

| 名前と ID | 検証した形式・見分け方 |
| --- | --- |
| Claude Code `claude` | `~/.claude/projects/` の JSONL。子は `<id>/subagents/agent-*.jsonl`。`parent` は親の ID |
| Codex `codex` | `$CODEX_HOME/sessions/` の rollout JSONL。既定は `~/.codex`。プロンプトだけの履歴は返答の証拠に使えない |
| Gemini CLI `gemini` | `~/.gemini/tmp/*/chats/` の JSONL。Gemini Web は別スキル |
| Antigravity `antigravity` | `~/.gemini/antigravity/` と `~/.gemini/antigravity-cli/` の両方。`--client desktop` または `--client cli` を併用 |
| GitHub Copilot CLI `copilot` | `~/.copilot/session-state/*/events.jsonl` |
| VS Code Copilot Chat `copilot-chat` | VS Code の `workspaceStorage/*/GitHub.copilot-chat/transcripts/` の JSONL |
| Cursor `cursor` | `~/.cursor/projects/*/agent-transcripts/` の CLI JSONL。IDE の `state.vscdb` は別形式 |
| OpenCode `opencode` | `opencode.db` の session / message / part |
| Qwen Code `qwen` | `~/.qwen/projects/*/chats/` の JSONL |
| Grok Build `grok` | `~/.grok/sessions/` の `summary.json` と `updates.jsonl` |
| pi `pi` | `~/.pi/agent/sessions/` の JSONL |
| aider `aider` | `.aider.chat.history.md` |
| Amp `amp` | ローカルにある `threads/*.json` のみ。クラウドから取得しない |
| Goose `goose` | `.local/share/goose/sessions/` の JSONL |
| Continue `continue` | `~/.continue/sessions/` の JSON |
| Cline `cline` | `~/.cline/data/sessions/*/*.messages.json` |
| Roo Code `roo` | `tasks/*/api_conversation_history.json` |
| OpenClaw `openclaw` | `~/.openclaw/agents/*/sessions/` の JSONL |
| Hermes `hermes` | ローカル SQLite の messages。外部 PostgreSQL は対象外 |
| Zed `zed` | SQLite の threads に格納された JSON |

## 版によって追加される検索先

| 検証した版 | 追加の ID | 検証した形式 |
| --- | --- | --- |
| v0.26.3、v0.27.0 | FreeHand `freehand` | `~/.freehand/sessions/*/transcript.json` |
| v0.26.3、v0.27.0 | Zenflow `zenflow` | `zenflow/db.sqlite` のチャットと実行ログ |
| v0.27.0 | PI-Desktop `pi-desktop` | `~/.pi-desktop/sessions/*.jsonl` |
| v0.27.0 | Pi Roam `pi-roam` | `pis/*/workers/*/store.sqlite` |

`pi`、`pi-desktop`、`pi-roam`、Oh My Pi (`omp`) は別々の検索先。
Claude Code の `CLAUDE_CONFIG_DIR`、Codex の `CODEX_HOME` などが設定されると既定の場所は変わる。
複数プロファイルがある場合は対象のプロファイルと同じ環境から利用する。
アカウントや設定ファイルの内容を表示しない。

## ほかの ID

v0.27.0 の残りの 33 件は [公式レジストリ](https://github.com/vshulcz/deja-vu/blob/v0.27.0/docs/registry/README.md) で形式を確認できる。
同じ `search`、`last`、`tail` を利用できるが、当プロジェクトでの実検索テストは上表が対象。

- `ante`、`cherrystudio`、`clawcode`、`codearts`、`codebuddy`、`codewhale`、`commandcode`、`crush`
- `deepseek`、`devin`、`doubao`、`gigacode`、`gjc`、`jetbrains`、`junie`、`kilocode`、`kimchi`、`kimi`、`kiro`
- `mcode`、`mimo`、`muse`、`omnigent`、`omp`、`orca`、`prime`、`qoder`、`reasonix`
- `senpi`、`teleagent`、`trae`、`windsurf`、`zcode`

個々の読み取り機能には `sqlite3` や `zstd` が必要な場合がある。
検索できる範囲と、セッションを再開・移行できる範囲は異なる。
[公式対応表](https://vshulcz.github.io/deja-vu/guide/harnesses.html) ・ [検索と切り分け](cli-reference.md)
