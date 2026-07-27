# novel-memory

A Codex Skill for durable, evidence-backed continuity memory in long-form fiction.

`novel-memory` treats the manuscript as the source of truth and maintains a
searchable `.novel-memory/` index for:

- character state and knowledge boundaries;
- chronology, locations, objects, injuries, promises, and world rules;
- foreshadowing and unresolved plot threads;
- chapter summaries with manuscript evidence;
- append-only revisions and explicit retcons;
- recovery after context compaction or across separate Codex tasks.

## Install

Copy this repository into your Codex Skills directory:

```powershell
Copy-Item -Recurse novel-memory "$env:USERPROFILE\.codex\skills\novel-memory"
```

Restart Codex, then ask:

```text
Use $novel-memory. The novel root is D:\MyNovel.
Retrieve continuity evidence before writing chapter 18, save the chapter,
update memory, and run verify.
```

## Memory modes

Choose exactly one writer for each chapter version:

1. **Manual:** Codex runs the before/after workflow; no watcher.
2. **One-shot:** save chapters, then run one `watch --once` catch-up scan.
3. **Continuous:** keep one watcher running; editors only change manuscript files.

Do not combine manual record updates with watcher processing for the same chapter
version.

## CLI

Initialize:

```powershell
python scripts/novel_memory.py init "D:\MyNovel"
```

Query:

```powershell
python scripts/novel_memory.py query "D:\MyNovel" --terms "character" "key" "location"
```

Verify:

```powershell
python scripts/novel_memory.py verify "D:\MyNovel"
```

Optional continuous watcher:

```powershell
python scripts/novel_memory.py watch "D:\MyNovel" --manuscript manuscript
```

The watcher uses an already logged-in `codex exec` session. Read
[automation notes](references/automation.md) before enabling it.

## Project layout

```text
novel-memory/
├── SKILL.md
├── agents/openai.yaml
├── references/
│   ├── automation.md
│   └── schema.md
└── scripts/novel_memory.py
```

## Status

The Skill and representative watcher flows have been structurally validated and
tested with isolated benchmark cases. The automatic watcher remains dependent on
the local Codex CLI, its login, and the applicable subscription limits.

## License

No license has been granted yet. All rights are reserved unless the repository
owner adds a license.
