# Automatic watcher

The watcher turns stable manuscript-file saves into validated memory updates. It
uses the existing logged-in `codex` command and needs no separate API key.

## Guarantees

- Child extraction uses `--ephemeral` and `--sandbox read-only`.
- `NOVEL_MEMORY_AUTOMATION_CHILD=1` blocks recursive watchers.
- Files are processed serially.
- A novel-root lock prevents two watcher processes from writing concurrently.
- SHA-256 state prevents duplicate processing of unchanged files.
- Record-level source hashes make retries idempotent after a partial failure.
- State advances only after validated records and the summary are written.
- Edited chapters append later revisions using stable record IDs.
- Facts removed from an edited chapter receive an automatic `retconned` revision.
- Failures are logged and retried because their hashes are not marked complete.

## Cost and privacy

Every changed chapter causes one Codex invocation and sends that chapter text to
the configured Codex service. Stop the watcher before bulk formatting, renaming,
or moving files. Prefer `--once` for deliberate batch updates.

Defaults are `manuscript`, `*.md`, a five-second settle delay, and a two-second poll
interval. Override them with `--manuscript`, `--pattern`, `--settle-seconds`, and
`--poll-seconds`.

For testing or compatible wrappers, set `NOVEL_MEMORY_CODEX_BIN` and optionally
`NOVEL_MEMORY_CODEX_ARGS_PREFIX_JSON`, a JSON array inserted before `exec`.
