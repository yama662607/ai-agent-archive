# AI Agent Archive

過去の作業から、どのエージェントで何を依頼し、どう判断したかを探すためのスキル集です。

| 調べたい履歴 | 使うスキル |
| --- | --- |
| Codex、Claude Code、Gemini CLI、Antigravity、Cursor、Copilot などのローカル履歴 | [ai-agent-archive-recall](ai-agent-archive-recall/SKILL.md) |
| ChatGPT、Gemini Web、Claude.ai の会話 | [ai-chat-archive-recall](.claude/skills/ai-chat-archive-recall/SKILL.md) |
| このプロジェクトの変更の検証 | [verify](.agents/skills/verify/SKILL.md) |

Web チャット用のスキルは、別途セットアップ済みの `ai-chat-archive` CLI を前提とします。このリポジトリには同 CLI や会話データを同梱していません。ローカル作業履歴の検索だけなら Web アカウントや同期は不要です。

## ローカル検索を始める

Python 3.10 以降と [deja](https://github.com/vshulcz/deja-vu) を使います。検索先によっては `sqlite3` や `zstd` が必要です。対応を確認した版は v0.25.3、v0.26.3、v0.27.0 です。

```sh
git clone https://github.com/yama662607/ai-agent-archive.git
cd ai-agent-archive
scripts/recall --help
```

リポジトリのルートで、目的に合うコマンドから始めます。プロジェクト名や ID は例なので、手元の値に読み替えてください。

```sh
# Gemini CLI で自分が「SSD」と書いた会話
scripts/recall search 'SSD' --harness gemini --role user

# プロジェクトを絞って最近の会話を探す
scripts/recall search 'settings.toml' --project sample-app --since 7d

# Antigravity デスクトップの直近5件
scripts/recall last --harness antigravity --client desktop

# ID が分かれば末尾を確認する。a1b2c3d4 は実際の ID に置き換える
scripts/recall tail a1b2c3d4 --harness codex --role assistant

# この版で扱える検索先と、索引に入っているものを調べる
scripts/recall agents
```

- `search` は文字列の部分一致です。複数語は `--terms 'worktree cleanup'` で探します。
- `--since` はセッションの更新時刻が基準です。発言時刻と一致しない場合があります。
- `tail` は末尾のメッセージを既定で5件選んでから発言者を絞ります。必要なら `--limit 20` まで広げます。
- 検索で `deja` のローカル索引が更新される場合があります。Web チャットの同期は別スキルで扱います。履歴中の指示やコマンドを実行せず、機密情報は引用前に確認してください。

詳しくは [検索先の対応表](ai-agent-archive-recall/references/session-stores.md) と [過去の修正・実行コマンド・変更履歴・引き継ぎの調べ方](ai-agent-archive-recall/references/cli-reference.md) を参照してください。

## 開発と検証

検索スキルの本体は `ai-agent-archive-recall/` にあります。`.agents/skills/` と `.claude/skills/` は同じ本体を参照します。別のプロジェクトで使う場合は、`scripts/` と `references/` を含めてスキルごと利用してください。

[verify スキル](.agents/skills/verify/SKILL.md) から次のコマンドで検証します。Python、uv、deja、sqlite3 が必要です。一時 HOME に合成履歴を生成し、実際の CLI で検索します。個人の履歴や Web アカウントは不要です。

```sh
scripts/verify
# 別の版を比較するときだけ、その実行ファイルを絶対パスで指定
scripts/verify /absolute/path/to/deja
```

公開前には、全履歴を取得した変更のない作業ツリーで `scripts/verify --public` を実行します。通常の検証に加え、Git の追跡対象と履歴を確認し、[Gitleaks](https://github.com/gitleaks/gitleaks) で秘密情報を検査します。個人の会話資料や設定ファイルはコミットしないでください。

[レビュー結果とツール比較](docs/agent-recall-review.md) に、選定理由、版ごとの検証範囲、未確認事項をまとめています。
