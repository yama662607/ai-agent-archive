# AGENTS.md

Guidelines for agents working in this repository.

## Git Workflow

- Do not commit or push directly to the `main` branch.
- When working on implementation, always use `git worktree` and work on a dedicated worktree.
- Use conventional prefixes like `feature/<topic>`, `fix/<topic>`, or `docs/<topic>` when creating new branches.

## Repository Overview

- This repository manages AI agent memory and recall skills (`ai-chat-archive-recall`, `ai-agent-archive-recall`).
- Development and references for agent session analysis live in `docs/` and `ai-agent-archive-recall/references/`.

## Verification

- Keep the coding-session skill in `ai-agent-archive-recall/`. Project skill entries link to their canonical directories.
- Use the project `verify` skill and run `scripts/verify` from the root. To check another build, use `scripts/verify /absolute/path/to/deja`.
- Use synthetic sessions in an isolated home. Keep archived conversations in `docs/session-file-*.md` out of fixtures and commits.
- Before publication run `scripts/verify --public` from a clean, full Git checkout with Gitleaks installed.
