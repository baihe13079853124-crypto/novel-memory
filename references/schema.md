# Memory schema

## Principles

- JSONL files are append-only revision logs.
- The latest valid revision of an `id` is its current state.
- `canon_state` is one of `canon`, `belief`, `rumor`, `lie`, `planned`, `retconned`.
- Every canon claim needs a source locator.

## Common fields

```json
{
  "id": "stable-readable-id",
  "revision": 1,
  "chapter": 17,
  "source": "manuscript/volume-01/chapter-017.md",
  "locator": "paragraph 42",
  "evidence": "short exact phrase",
  "canon_state": "canon",
  "tags": ["林遥", "钥匙"]
}
```

## Event

Required common fields plus:

```json
{
  "time": "景曜历412年霜月初三/傍晚",
  "location": "旧宅书房",
  "participants": ["林遥"],
  "facts": ["林遥把钥匙放进第三层抽屉"],
  "knowledge": {
    "林遥": "knows",
    "周恪": "unknown"
  }
}
```

## Entity state

Required common fields plus:

```json
{
  "entity": "林遥",
  "entity_type": "character",
  "state": {
    "location": "旧宅",
    "injury": "左手轻伤",
    "possessions": [],
    "relationships": {"周恪": "警惕"},
    "knowledge": ["钥匙位于第三层抽屉"]
  }
}
```

Entity types may include `character`, `location`, `object`, `faction`, `rule`, or `relationship`.

## Foreshadowing or plot thread

Required common fields plus:

```json
{
  "setup": "钥匙被放回未上锁的抽屉",
  "status": "open",
  "known_by": ["林遥"],
  "unknown_to": ["周恪"],
  "intended_payoff": "周恪发现账本",
  "constraints": ["第43章前周恪不能发现钥匙"],
  "supersedes": null
}
```

Statuses: `open`, `advanced`, `paid-off`, `abandoned`, `retconned`.

## Chapter summary

Use Markdown with frontmatter:

```yaml
---
chapter: 17
source: manuscript/volume-01/chapter-017.md
pov: 林遥
time_start: 景曜历412年霜月初三/下午
time_end: 景曜历412年霜月初三/夜
locations: [旧宅书房]
---
```

Then include: factual sequence, state changes, knowledge changes, new questions, advanced/payoff threads, and exact source locators.
