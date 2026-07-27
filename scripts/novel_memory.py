#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

KINDS = {
    "event": "events.jsonl",
    "entity": "entities.jsonl",
    "foreshadowing": "foreshadowing.jsonl",
}
COMMON_REQUIRED = {
    "id", "revision", "chapter", "source", "locator",
    "evidence", "canon_state", "tags",
}
KIND_REQUIRED = {
    "event": {"time", "location", "participants", "facts", "knowledge"},
    "entity": {"entity", "entity_type", "state"},
    "foreshadowing": {
        "setup", "status", "known_by", "unknown_to",
        "intended_payoff", "constraints",
    },
}
CANON_STATES = {"canon", "belief", "rumor", "lie", "planned", "retconned"}
THREAD_STATES = {"open", "advanced", "paid-off", "abandoned", "retconned"}
AUTOMATION_STATE = "automation-state.json"


def memory_dir(root):
    return Path(root).resolve() / ".novel-memory"


def initialize(root):
    base = memory_dir(root)
    (base / "summaries").mkdir(parents=True, exist_ok=True)
    manifest = base / "manifest.json"
    if not manifest.exists():
        manifest.write_text(json.dumps({
            "schema_version": 1,
            "description": "Derived continuity memory; manuscript remains authoritative."
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for filename in KINDS.values():
        (base / filename).touch(exist_ok=True)
    print(base)


def load_json(path):
    if path == "-":
        return json.load(sys.stdin)
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_record(kind, record):
    missing = sorted((COMMON_REQUIRED | KIND_REQUIRED[kind]) - set(record))
    errors = [f"missing fields: {', '.join(missing)}"] if missing else []
    if not isinstance(record.get("id"), str) or not record.get("id", "").strip():
        errors.append("id must be a non-empty string")
    if not isinstance(record.get("revision"), int) or record.get("revision", 0) < 1:
        errors.append("revision must be a positive integer")
    if record.get("canon_state") not in CANON_STATES:
        errors.append(f"canon_state must be one of {sorted(CANON_STATES)}")
    if not isinstance(record.get("tags"), list):
        errors.append("tags must be an array")
    if kind == "foreshadowing" and record.get("status") not in THREAD_STATES:
        errors.append(f"status must be one of {sorted(THREAD_STATES)}")
    return errors


def iter_records(path):
    if not path.exists():
        return
    with path.open("r", encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if line.strip():
                yield number, json.loads(line)


def record(root, kind, json_file):
    base = memory_dir(root)
    if not (base / "manifest.json").exists():
        raise ValueError("memory is not initialized")
    item = load_json(json_file)
    errors = validate_record(kind, item)
    if errors:
        raise ValueError("; ".join(errors))
    target = base / KINDS[kind]
    latest_revision = 0
    for _, previous in iter_records(target):
        if previous.get("id") == item["id"]:
            latest_revision = max(latest_revision, previous.get("revision", 0))
    if item["revision"] <= latest_revision:
        raise ValueError(
            f"revision must exceed existing revision {latest_revision} for id {item['id']}"
        )
    with target.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"recorded {kind}:{item['id']} revision {item['revision']}")


def append_automatic_record(root, kind, item, source_hash):
    target = memory_dir(root) / KINDS[kind]
    latest = 0
    for _, previous in iter_records(target):
        if previous.get("id") == item.get("id"):
            if previous.get("_automation_source_hash") == source_hash:
                return False
            latest = max(latest, previous.get("revision", 0))
    stored = dict(item)
    stored["revision"] = latest + 1
    stored["_automation_source_hash"] = source_hash
    errors = validate_record(kind, stored)
    if errors:
        raise ValueError(f"{kind}: " + "; ".join(errors))
    with target.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(stored, ensure_ascii=False, separators=(",", ":")) + "\n")
    return True


def retire_missing_records(root, kind, source_name, current_ids, source_hash):
    target = memory_dir(root) / KINDS[kind]
    latest = {}
    for _, item in iter_records(target):
        item_id = item.get("id")
        if item.get("source") == source_name and item.get("_automation_source_hash"):
            if item_id not in latest or item.get("revision", 0) > latest[item_id].get("revision", 0):
                latest[item_id] = item
    retired = 0
    for item_id, previous in latest.items():
        if item_id in current_ids or previous.get("canon_state") == "retconned":
            continue
        tombstone = dict(previous)
        tombstone["canon_state"] = "retconned"
        tombstone["tags"] = sorted(set(tombstone.get("tags", [])) | {"auto-retconned"})
        tombstone["_automation_reason"] = "record absent after source chapter re-extraction"
        if kind == "foreshadowing":
            tombstone["status"] = "retconned"
        if append_automatic_record(root, kind, tombstone, source_hash):
            retired += 1
    return retired


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def state_path(root):
    return memory_dir(root) / AUTOMATION_STATE


def load_state(root):
    path = state_path(root)
    if not path.exists():
        return {"version": 1, "files": {}}
    state = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or not isinstance(state.get("files"), dict):
        raise ValueError(f"invalid automation state: {path}")
    return state


def save_state(root, state):
    path = state_path(root)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp"
    ) as handle:
        json.dump(state, handle, ensure_ascii=False, indent=2)
        temporary = Path(handle.name)
    temporary.replace(path)


def extraction_prompt(root, source):
    relative = source.relative_to(root).as_posix()
    text = source.read_text(encoding="utf-8")
    return f"""Extract novel continuity into exactly one JSON object. No Markdown fence.
SOURCE: {relative}
Return:
{{"summary_markdown":"...", "event":[], "entity":[], "foreshadowing":[]}}
Each record requires id, revision, chapter, source, locator, evidence, canon_state,
tags plus these fields:
event: time, location, participants, facts, knowledge
entity: entity, entity_type, state
foreshadowing: setup, status, known_by, unknown_to, intended_payoff, constraints
canon_state must be canon, belief, rumor, lie, planned, or retconned.
foreshadowing status must be open, advanced, paid-off, abandoned, or retconned.
Use source exactly "{relative}", short exact evidence, and stable IDs derived from
chapter + kind + occurrence order. Use revision 1; the importer assigns revisions.
Record only text-supported facts. Empty arrays are allowed.

--- BEGIN NOVEL TEXT ---
{text}
--- END NOVEL TEXT ---
"""


def run_extractor(root, source):
    if os.environ.get("NOVEL_MEMORY_AUTOMATION_CHILD") == "1":
        raise RuntimeError("refusing recursive novel-memory automation")
    executable = os.environ.get("NOVEL_MEMORY_CODEX_BIN", "codex")
    prefix = json.loads(os.environ.get("NOVEL_MEMORY_CODEX_ARGS_PREFIX_JSON", "[]"))
    if not isinstance(prefix, list) or not all(isinstance(value, str) for value in prefix):
        raise ValueError("NOVEL_MEMORY_CODEX_ARGS_PREFIX_JSON must be a JSON string array")
    with tempfile.TemporaryDirectory(prefix="novel-memory-") as temp_dir:
        output = Path(temp_dir) / "result.json"
        command = [
            executable, *prefix, "exec", "--ephemeral", "--sandbox", "read-only",
            "--skip-git-repo-check", "--color", "never",
            "--output-last-message", str(output), "-"
        ]
        environment = os.environ.copy()
        environment["NOVEL_MEMORY_AUTOMATION_CHILD"] = "1"
        completed = subprocess.run(
            command, input=extraction_prompt(root, source), text=True,
            encoding="utf-8", errors="replace", cwd=root, env=environment,
            capture_output=True, check=False
        )
        if completed.returncode:
            detail = completed.stderr.strip() or completed.stdout.strip()
            raise RuntimeError(f"codex exec failed ({completed.returncode}): {detail[-2000:]}")
        if not output.exists():
            raise RuntimeError("codex exec produced no output file")
        package = json.loads(output.read_text(encoding="utf-8-sig"))
    if not isinstance(package, dict) or not isinstance(package.get("summary_markdown"), str):
        raise ValueError("extractor output lacks summary_markdown")
    for kind in KINDS:
        if not isinstance(package.get(kind), list):
            raise ValueError(f"extractor field {kind} must be an array")
        for item in package[kind]:
            candidate = dict(item)
            candidate["revision"] = 1
            errors = validate_record(kind, candidate)
            if errors:
                raise ValueError(f"{kind}: " + "; ".join(errors))
    return package


def process_file(root, source, state):
    relative = source.relative_to(root).as_posix()
    digest = sha256_file(source)
    if state["files"].get(relative, {}).get("sha256") == digest:
        return False
    package = run_extractor(root, source)
    counts = {}
    for kind in KINDS:
        current_ids = {item["id"] for item in package[kind]}
        retired = retire_missing_records(root, kind, relative, current_ids, digest)
        written = 0
        for item in package[kind]:
            if append_automatic_record(root, kind, item, digest):
                written += 1
        counts[kind] = {"written": written, "retired": retired}
    summary_name = relative.replace("/", "__") + ".md"
    (memory_dir(root) / "summaries" / summary_name).write_text(
        package["summary_markdown"].rstrip() + "\n", encoding="utf-8"
    )
    state["files"][relative] = {
        "sha256": digest,
        "processed_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "counts": counts,
    }
    save_state(root, state)
    print(f"processed {relative}: " + " ".join(
        f"{kind}=written:{value['written']},retired:{value['retired']}"
        for kind, value in counts.items()
    ))
    return True


def log_automation_error(root, source, error):
    target = memory_dir(root) / "automation-errors.jsonl"
    entry = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "source": source.relative_to(root).as_posix(),
        "error": f"{type(error).__name__}: {error}",
    }
    with target.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def watch(root, manuscript, pattern, settle_seconds, poll_seconds, once):
    if os.environ.get("NOVEL_MEMORY_AUTOMATION_CHILD") == "1":
        raise RuntimeError("refusing to start a watcher inside an automation child")
    root = Path(root).resolve()
    initialize(root)
    if settle_seconds < 0 or poll_seconds < 0:
        raise ValueError("settle and poll seconds must be non-negative")
    source_root = Path(manuscript)
    if not source_root.is_absolute():
        source_root = root / source_root
    source_root = source_root.resolve()
    try:
        source_root.relative_to(root)
    except ValueError as error:
        raise ValueError("manuscript directory must be inside the novel root") from error
    if not source_root.exists():
        raise FileNotFoundError(f"manuscript directory does not exist: {source_root}")
    lock_path = memory_dir(root) / "watcher.lock"
    try:
        lock_handle = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as error:
        raise RuntimeError(f"another watcher holds {lock_path}; remove it only if that process is stopped") from error
    try:
        os.write(lock_handle, str(os.getpid()).encode("ascii"))
        os.close(lock_handle)
        state = load_state(root)
        print(f"watching {source_root} ({pattern}); Ctrl+C to stop")
        while True:
            try:
                sources = sorted(path for path in source_root.rglob(pattern) if path.is_file())
            except OSError as error:
                print(f"ERROR scanning {source_root}: {error}", file=sys.stderr)
                sources = []
            for source in sources:
                try:
                    if time.time() - source.stat().st_mtime < settle_seconds:
                        continue
                    process_file(root, source, state)
                except Exception as error:
                    try:
                        log_automation_error(root, source, error)
                    except Exception as log_error:
                        print(f"ERROR logging failure: {log_error}", file=sys.stderr)
                    print(f"ERROR {source.relative_to(root)}: {error}", file=sys.stderr)
            if once:
                return
            time.sleep(poll_seconds)
    finally:
        lock_path.unlink(missing_ok=True)


def searchable_files(base):
    yield from (base / name for name in KINDS.values())
    summaries = base / "summaries"
    if summaries.exists():
        yield from summaries.rglob("*.md")


def query(root, terms, limit):
    base = memory_dir(root)
    lowered = [term.casefold() for term in terms]
    matches = []
    for path in searchable_files(base):
        if not path.exists():
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            folded = line.casefold()
            score = sum(folded.count(term) for term in lowered)
            if score:
                matches.append((score, str(path.relative_to(base)), number, line))
    matches.sort(key=lambda row: (-row[0], row[1], row[2]))
    for score, filename, number, line in matches[:limit]:
        print(f"{filename}:{number}\t{score}\t{line}")
    return 0 if matches else 1


def verify(root):
    base = memory_dir(root)
    failures = []
    counts = {}
    for kind, filename in KINDS.items():
        latest = {}
        path = base / filename
        try:
            rows = list(iter_records(path))
        except (json.JSONDecodeError, OSError) as error:
            failures.append(f"{filename}: {error}")
            continue
        counts[kind] = len(rows)
        for line, item in rows:
            for error in validate_record(kind, item):
                failures.append(f"{filename}:{line}: {error}")
            item_id = item.get("id")
            revision = item.get("revision", 0)
            if item_id in latest and revision <= latest[item_id]:
                failures.append(
                    f"{filename}:{line}: revision {revision} does not exceed "
                    f"{latest[item_id]} for {item_id}"
                )
            latest[item_id] = max(revision, latest.get(item_id, 0))
            source = item.get("source")
            if source and not (Path(root) / source).exists():
                failures.append(f"{filename}:{line}: source does not exist: {source}")
    if failures:
        for failure in failures:
            print(f"ERROR {failure}", file=sys.stderr)
        return 1
    print("OK " + " ".join(f"{kind}={count}" for kind, count in counts.items()))
    return 0


def main():
    parser = argparse.ArgumentParser(description="Durable long-form fiction memory")
    commands = parser.add_subparsers(dest="command", required=True)
    init_parser = commands.add_parser("init")
    init_parser.add_argument("root")
    record_parser = commands.add_parser("record")
    record_parser.add_argument("root")
    record_parser.add_argument("--kind", choices=KINDS, required=True)
    record_parser.add_argument("--json-file", required=True)
    query_parser = commands.add_parser("query")
    query_parser.add_argument("root")
    query_parser.add_argument("--terms", nargs="+", required=True)
    query_parser.add_argument("--limit", type=int, default=20)
    verify_parser = commands.add_parser("verify")
    verify_parser.add_argument("root")
    watch_parser = commands.add_parser("watch")
    watch_parser.add_argument("root")
    watch_parser.add_argument("--manuscript", default="manuscript")
    watch_parser.add_argument("--pattern", default="*.md")
    watch_parser.add_argument("--settle-seconds", type=float, default=5.0)
    watch_parser.add_argument("--poll-seconds", type=float, default=2.0)
    watch_parser.add_argument("--once", action="store_true")
    status_parser = commands.add_parser("status")
    status_parser.add_argument("root")
    args = parser.parse_args()
    try:
        if args.command == "init":
            initialize(args.root)
            return 0
        if args.command == "record":
            record(args.root, args.kind, args.json_file)
            return 0
        if args.command == "query":
            return query(args.root, args.terms, args.limit)
        if args.command == "watch":
            watch(
                args.root, args.manuscript, args.pattern,
                args.settle_seconds, args.poll_seconds, args.once
            )
            return 0
        if args.command == "status":
            print(json.dumps(load_state(args.root), ensure_ascii=False, indent=2))
            return 0
        return verify(args.root)
    except (ValueError, OSError, RuntimeError, json.JSONDecodeError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
