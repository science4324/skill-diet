#!/usr/bin/env python3
"""Read-only inventory and usage audit for locally installed Agent skills."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Iterable


DEFAULT_ROOTS = (
    Path.home() / ".codex" / "skills",
    Path.home() / ".claude" / "skills",
    Path.home() / ".agents" / "skills",
    Path.home() / ".grok" / "skills",
)

LOG_ROOTS = (
    ("codex", Path.home() / ".codex" / "sessions"),
    ("codex-archived", Path.home() / ".codex" / "archived_sessions"),
    ("claude", Path.home() / ".claude" / "projects"),
)

PAID_SIGNALS = {
    "OpenAI API": ("openai api", "api.openai.com"),
    "Anthropic API": ("anthropic api", "api.anthropic.com"),
    "Google Gemini API": ("gemini api", "generativelanguage.googleapis.com"),
    "ElevenLabs": ("elevenlabs",),
    "RunPod": ("runpod",),
    "TikHub": ("tikhub",),
    "Replicate": ("replicate api", "replicate.com"),
    "Stripe": ("stripe",),
}

STOP_WORDS = {
    "skill", "skills", "agent", "agents", "codex", "claude", "use", "using",
    "when", "user", "users", "tool", "tools", "this", "that", "with", "from",
    "for", "and", "or", "in", "the", "new", "ai", "generation", "generating",
    "local", "support", "supports", "适用", "用于", "使用",
    "用户", "工具", "功能", "进行", "支持", "任务", "触发", "方式",
    "wrapper", "code", "wants", "want", "create", "list", "trigger", "triggers",
    "include", "includes", "claude-code-video-toolkit",
}


def parse_frontmatter(text: str, fallback: str) -> tuple[str, str]:
    if not text.startswith("---"):
        return fallback, ""
    match = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    if not match:
        return fallback, ""
    block = match.group(1)
    name_match = re.search(r"(?m)^name:\s*[\"']?([^\n\"']+)", block)
    desc_match = re.search(r"(?ms)^description:\s*(?:[>|]-?\s*\n(?P<block>(?:[ \t]+.*\n?)+)|[\"']?(?P<line>[^\n\"']+))", block)
    name = name_match.group(1).strip() if name_match else fallback
    description = ""
    if desc_match:
        raw = desc_match.group("block") or desc_match.group("line") or ""
        description = " ".join(line.strip() for line in raw.splitlines()).strip()
    return name, description


def skill_records(roots: Iterable[Path]) -> list[dict]:
    records: list[dict] = []
    seen_real: dict[str, int] = {}
    for root in roots:
        root = root.expanduser()
        if not root.exists():
            continue
        for skill_md in root.rglob("SKILL.md"):
            try:
                real = skill_md.resolve()
                text = real.read_text(encoding="utf-8", errors="replace")
                stat = real.stat()
            except OSError:
                continue
            key = os.path.normcase(str(real))
            if key in seen_real:
                records[seen_real[key]]["install_paths"].append(str(skill_md))
                continue
            name, description = parse_frontmatter(text, real.parent.name)
            record = {
                "name": name,
                "description": description,
                "path": str(real.parent),
                "skill_md": str(real),
                "install_paths": [str(skill_md)],
                "filesystem_age_days": max(0, (dt.datetime.now().timestamp() - stat.st_ctime) // 86400),
                "last_detected_use": None,
                "usage_source": None,
                "paid_service_signals": detect_paid_signals(text),
            }
            seen_real[key] = len(records)
            records.append(record)
    return sorted(records, key=lambda item: item["name"].lower())


def detect_paid_signals(text: str) -> list[str]:
    """Find declared dependencies, not incidental mentions of a service."""
    dependency_words = (
        "api key", "apikey", "requires", "required", "requirement", "dependency",
        "environment variable", "subscription", "billing", "paid", "付费", "订阅",
        "密钥", "环境变量", "需要", "调用", "credits",
    )
    lines = [line.lower() for line in text.splitlines()]
    found: list[str] = []
    for service, needles in PAID_SIGNALS.items():
        for index, line in enumerate(lines):
            if not any(needle in line for needle in needles):
                continue
            context = " ".join(lines[max(0, index - 1) : index + 2])
            if any(word in context for word in dependency_words):
                found.append(service)
                break
    return found


def parse_timestamp(value: object, fallback: float) -> dt.datetime:
    if isinstance(value, str):
        try:
            return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            pass
    return dt.datetime.fromtimestamp(fallback, tz=dt.timezone.utc)


def is_skill_read_event(obj: dict, raw: str, source: str) -> tuple[bool, str]:
    if "SKILL.md" not in raw and "skill.md" not in raw.lower():
        return False, ""
    if source.startswith("codex"):
        if obj.get("type") != "response_item":
            return False, ""
        payload = obj.get("payload") or {}
        if payload.get("type") not in {"custom_tool_call", "function_call"}:
            return False, ""
        return True, str(payload.get("input") or payload.get("arguments") or "")
    # Claude project logs use tool_use entries. Avoid matching system prompt catalogs.
    if '"tool_use"' not in raw and '"type":"tool_use"' not in raw.replace(" ", ""):
        return False, ""
    return True, raw


def scan_usage(records: list[dict]) -> None:
    aliases: list[tuple[dict, list[str]]] = []
    for record in records:
        path = Path(record["path"])
        variants = {
            str(path / "SKILL.md").replace("\\", "/").lower(),
            f"/{path.name.lower()}/skill.md",
            f"\\{path.name.lower()}\\skill.md",
        }
        aliases.append((record, sorted(variants, key=len, reverse=True)))

    for source, root in LOG_ROOTS:
        if not root.exists():
            continue
        for log_file in root.rglob("*.jsonl"):
            try:
                fallback = log_file.stat().st_mtime
                with log_file.open("r", encoding="utf-8", errors="replace") as handle:
                    for raw in handle:
                        if "skill.md" not in raw.lower():
                            continue
                        try:
                            obj = json.loads(raw)
                        except json.JSONDecodeError:
                            continue
                        relevant, haystack = is_skill_read_event(obj, raw, source)
                        if not relevant:
                            continue
                        normalized = haystack.replace("\\\\", "/").replace("\\", "/").lower()
                        timestamp = parse_timestamp(obj.get("timestamp"), fallback)
                        for record, variants in aliases:
                            if any(v.replace("\\", "/") in normalized for v in variants):
                                previous = record.get("_last_use_dt")
                                if previous is None or timestamp > previous:
                                    record["_last_use_dt"] = timestamp
                                    record["last_detected_use"] = timestamp.isoformat()
                                    record["usage_source"] = f"{source}:{log_file.name}"
            except OSError:
                continue

    now = dt.datetime.now(dt.timezone.utc)
    for record in records:
        stamp = record.pop("_last_use_dt", None)
        record["days_since_use"] = (now - stamp.astimezone(dt.timezone.utc)).days if stamp else None
        age = record["days_since_use"]
        if age is None:
            record["usage_band"] = "unknown"
        elif age <= 15:
            record["usage_band"] = "recent"
        elif age <= 30:
            record["usage_band"] = "watch"
        else:
            record["usage_band"] = "over-30-days"


def tokens(text: str) -> Counter[str]:
    lower = text.lower()
    terms = re.findall(r"[a-z0-9][a-z0-9+._-]{1,}|[\u4e00-\u9fff]{2,}", lower)
    output: list[str] = []
    for term in terms:
        if re.fullmatch(r"[\u4e00-\u9fff]+", term):
            output.extend(term[i : i + 2] for i in range(len(term) - 1))
        elif term not in STOP_WORDS:
            output.append(term)
    return Counter(t for t in output if t not in STOP_WORDS)


def cosine(a: Counter[str], b: Counter[str]) -> float:
    if not a or not b:
        return 0.0
    numerator = sum(value * b.get(key, 0) for key, value in a.items())
    denominator = math.sqrt(sum(v * v for v in a.values()) * sum(v * v for v in b.values()))
    return numerator / denominator if denominator else 0.0


def overlap_candidates(records: list[dict], threshold: float) -> list[dict]:
    vectors = [tokens(f"{r['name']} {r['description']}") for r in records]
    pairs: list[dict] = []
    for left in range(len(records)):
        for right in range(left + 1, len(records)):
            score = cosine(vectors[left], vectors[right])
            shared = [key for key, _ in (vectors[left] & vectors[right]).most_common(8)]
            if score < threshold or (len(shared) < 2 and score < 0.75):
                continue
            pairs.append({
                "left": records[left]["name"],
                "right": records[right]["name"],
                "score": round(score, 3),
                "shared_terms": shared,
                "status": "needs-semantic-review",
            })
    return sorted(pairs, key=lambda item: item["score"], reverse=True)


def markdown_report(data: dict) -> str:
    records = data["skills"]
    lines = [
        "# Skill Diet audit",
        "",
        f"Scanned: {len(records)} unique Skills",
        f"Overlap candidates: {len(data['overlap_candidates'])}",
        "",
        "> Usage means an instruction-file read detected in supported local task logs. Unknown is not the same as unused.",
        "",
        "## Usage inventory",
        "",
        "| Skill | Last detected use | Band | Possible paid services | Path |",
        "|---|---:|---|---|---|",
    ]
    for item in records:
        last = item["last_detected_use"] or "not detected"
        paid = ", ".join(item["paid_service_signals"]) or "-"
        path = item["path"].replace("|", "\\|")
        lines.append(f"| {item['name']} | {last} | {item['usage_band']} | {paid} | `{path}` |")
    lines.extend(["", "## Overlap candidates", ""])
    if data["overlap_candidates"]:
        for pair in data["overlap_candidates"]:
            shared = ", ".join(pair["shared_terms"]) or "-"
            lines.append(f"- **{pair['left']} ↔ {pair['right']}** — lexical score {pair['score']}; shared: {shared}; semantic review required.")
    else:
        lines.append("No lexical overlap candidates exceeded the threshold.")
    lines.extend([
        "",
        "## Next step",
        "",
        "Read both SKILL.md files for each overlap candidate before recommending Keep, Watch for 15 days, or Removal candidate.",
    ])
    return "\n".join(lines) + "\n"


def audit(args: argparse.Namespace) -> int:
    roots = [Path(value).expanduser() for value in args.root] if args.root else list(DEFAULT_ROOTS)
    records = skill_records(roots)
    scan_usage(records)
    data = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "roots": [str(path) for path in roots],
        "skills": records,
        "overlap_candidates": overlap_candidates(records, args.threshold),
    }
    rendered = json.dumps(data, ensure_ascii=False, indent=2) + "\n" if args.json else markdown_report(data)
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Audit local Agent Skills without modifying them.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    audit_parser = subparsers.add_parser("audit", help="Generate a read-only Skill inventory.")
    audit_parser.add_argument("--root", action="append", default=[], help="Skills root; repeatable.")
    audit_parser.add_argument("--threshold", type=float, default=0.34, help="Lexical overlap threshold.")
    audit_parser.add_argument("--json", action="store_true", help="Emit JSON instead of Markdown.")
    audit_parser.add_argument("--output", help="Write output to this file.")
    audit_parser.set_defaults(handler=audit)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
