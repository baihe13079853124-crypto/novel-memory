---
name: novel-memory
description: Maintain durable, searchable continuity memory for long-form fiction, with optional automatic extraction from saved manuscript files through the logged-in Codex CLI. Use when planning, drafting, revising, or auditing a novel and Codex must preserve character knowledge, state changes, chronology, world rules, objects, promises, mysteries, foreshadowing, unresolved plot threads, chapter summaries, exact source evidence, or automatic continuity tracking across separate tasks and context compactions.
---

# Novel Memory

Treat manuscript text as primary evidence and `.novel-memory/` as a derived continuity index. Never let a generated summary silently override the manuscript.

## Locate or initialize memory

Find the novel root containing the manuscript. If `.novel-memory/manifest.json` is absent, run:

```powershell
python "<skill-dir>/scripts/novel_memory.py" init "<novel-root>"
```

Read [schema.md](references/schema.md) before creating or changing records.

## Choose exactly one memory writer

Before changing a chapter, assign that chapter to exactly one mode:

- **Manual mode:** do not run a watcher. The active Codex task performs the full
  before-writing and after-writing workflow below.
- **One-shot mode:** do not manually write memory. After one or more manuscript
  saves, run `watch --once`; it is the only memory writer for those file versions.
- **Continuous mode:** keep exactly one watcher terminal running. Codex and external
  editors change manuscript files only; the watcher is the only memory writer.

Never combine manual `record`/summary updates with one-shot or continuous processing
for the same chapter version. Never run one-shot while a continuous watcher is
active. Switch modes only at a chapter boundary after the current owner finishes
and verification succeeds.

Every mode uses the same closed loop:

1. Before writing, query relevant memory and open its cited manuscript evidence.
2. Build the scene packet, then write and save the chapter.
3. Let the selected writer update summaries and records.
4. Run `verify`; in watcher modes also inspect `status` and any automation errors.

## Before writing

1. Identify the scene's characters, locations, objects, plot threads, and time range.
2. Query each important term:

```powershell
python "<skill-dir>/scripts/novel_memory.py" query "<novel-root>" --terms "林遥" "钥匙" "第三层抽屉" --limit 30
```

3. Open the cited manuscript passages for all facts that constrain the scene. Do not rely only on summaries.
4. Build a compact scene packet containing:
   - current time and location;
   - each character's physical/emotional state;
   - what each character knows, believes, hides, and must not know;
   - active promises, objects, mysteries, and unresolved foreshadowing;
   - style/POV constraints relevant to this scene.
5. If records conflict, stop drafting that fact. Report both sources and resolve deliberately.

## After writing

1. Re-read the completed chapter.
2. Write a chapter summary under `.novel-memory/summaries/` with factual events, not interpretation.
3. Append immutable records for every continuity-changing fact:

```powershell
python "<skill-dir>/scripts/novel_memory.py" record "<novel-root>" --kind event --json-file event.json
python "<skill-dir>/scripts/novel_memory.py" record "<novel-root>" --kind entity --json-file character-state.json
python "<skill-dir>/scripts/novel_memory.py" record "<novel-root>" --kind foreshadowing --json-file thread.json
```

4. Include chapter, source file, and line or paragraph locator. Quote only the shortest exact phrase needed as evidence.
5. Run:

```powershell
python "<skill-dir>/scripts/novel_memory.py" verify "<novel-root>"
```

Do not claim continuity is updated unless verification succeeds.

## Optional automatic watcher

Start one watcher in a separate terminal to update memory after chapter files have
been stable for five seconds:

```powershell
python "<skill-dir>/scripts/novel_memory.py" watch "<novel-root>" --manuscript manuscript --pattern "*.md"
```

It invokes the logged-in `codex exec` in read-only, ephemeral mode, validates the
JSON result, appends revisions, updates the chapter summary, and records the file
hash only after success. It runs serially and does not process unchanged files
twice. Failures remain retryable and are written to
`.novel-memory/automation-errors.jsonl`.

Run one catch-up scan without keeping a process open:

```powershell
python "<skill-dir>/scripts/novel_memory.py" watch "<novel-root>" --manuscript manuscript --once --settle-seconds 0
python "<skill-dir>/scripts/novel_memory.py" status "<novel-root>"
```

Use file-save automation rather than hooking every keystroke or tool call. Read
[automation.md](references/automation.md) before enabling it.

If `codex exec` cannot run, do not call automation enabled merely because the
watcher process started. Stop repeated attempts, inspect `status` and
`.novel-memory/automation-errors.jsonl`, and verify the resolved Codex executable,
its execution permission, and CLI login state. Until one changed test chapter is
successfully extracted and `verify` passes, use manual mode or deliberately leave
new chapters pending for a later one-shot scan; do not process the same chapter by
both paths.

## Revision rules

- Append a new record with the same `id` and a higher `revision`; never rewrite history in place.
- Mark retcons explicitly with `status: retconned` and link the superseding record.
- Distinguish objective truth, character belief, rumor, lie, prophecy, and author plan.
- Track knowledge per character. Global event summaries are insufficient.
- Preserve exact dates, durations, quantities, injuries, possessions, locations, names, titles, and relationship stages.
- Keep planned future events separate from canon already present in the manuscript.

## Continuity audit

For every 10-20 chapters or before a volume boundary:

1. Run `verify`.
2. Query all records with unresolved/open status.
3. Compare character knowledge against dialogue and decisions.
4. Check travel time, ages, dates, injuries, inventories, power rules, and object locations.
5. Check every setup has a valid status: open, advanced, paid-off, abandoned, or retconned.
6. Produce findings with manuscript citations. Never auto-fix an intentional ambiguity.

## Context compaction

Before manually compacting a long Codex task, persist all new canon and open decisions using this workflow. After compaction or in a new task, reconstruct context from `.novel-memory/` and cited manuscript passages rather than trusting the conversational summary.
