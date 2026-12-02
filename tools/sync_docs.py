"""Синхронизирует docs/index.json по файлам docs/channels/*/docs.json и проверяет 24-языковое покрытие.

Использование:
    python tools/sync_docs.py           # пересчитать sha256 и обновить docs/index.json
    python tools/sync_docs.py --check   # проверить для CI: хеши и 24 локали актуальны
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
CHANNELS_DIR = DOCS_DIR / "channels"
INDEX_PATH = DOCS_DIR / "index.json"
RAW_BASE = os.environ.get(
    "HUB_RAW_BASE",
    "https://raw.githubusercontent.com/nasibullo03/PyBionic-Hub/main",
).rstrip("/")

EXPECTED_LANGS = (
    "en", "ru", "tg", "uz", "tr", "fa", "ar", "kk", "ky", "uk", "az", "de",
    "fr", "es", "pt", "it", "pl", "hi", "zh-cn", "ja", "ko", "id", "vi", "th",
)

CHANNEL_RANGES = {
    "v2.2": ("2.2.0", "2.2.*"),
    "v2.3": ("2.3.0", "2.3.*"),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


def validate_localized_map(obj: object, label: str, errors: list[str]) -> None:
    if not isinstance(obj, dict):
        errors.append(f"{label}: expected language map")
        return
    missing = [lang for lang in EXPECTED_LANGS if not str(obj.get(lang, "")).strip()]
    if missing:
        errors.append(f"{label}: missing/blank languages {missing}")
    corrupted = [lang for lang in EXPECTED_LANGS if "\ufffd" in str(obj.get(lang, "")) or "???" in str(obj.get(lang, ""))]
    if corrupted:
        errors.append(f"{label}: corrupted encoding/placeholders in {corrupted}")


def validate_docs_manifest(manifest: dict, channel_id: str, errors: list[str]) -> None:
    if int(manifest.get("schemaVersion", 0)) < 2:
        errors.append(f"{channel_id}: schemaVersion must be >= 2")
    for list_key in ("usage", "dev", "faq", "legalNotice"):
        items = manifest.get(list_key)
        if not isinstance(items, list) or not items:
            errors.append(f"{channel_id}: section '{list_key}' must be non-empty list")
            continue
        for idx, item in enumerate(items):
            item_id = item.get("id", f"#{idx}")
            validate_localized_map(item.get("title"), f"{channel_id}.{list_key}[{item_id}].title", errors)
            validate_localized_map(item.get("body"), f"{channel_id}.{list_key}[{item_id}].body", errors)

    validate_localized_map(manifest.get("aiPrompt"), f"{channel_id}.aiPrompt", errors)

    credits = manifest.get("credits", [])
    if not isinstance(credits, list) or len(credits) < 8:
        errors.append(f"{channel_id}: credits must contain >= 8 entries")
    else:
        for item in credits:
            validate_localized_map(item.get("note"), f"{channel_id}.credits[{item.get('name')}].note", errors)

    help_topics = manifest.get("helpTopics", {})
    if not isinstance(help_topics, dict) or len(help_topics) < 24:
        errors.append(f"{channel_id}: helpTopics must contain >= 24 entries")
    else:
        for topic_key, entry in help_topics.items():
            validate_localized_map(entry.get("title"), f"{channel_id}.helpTopics[{topic_key}].title", errors)
            validate_localized_map(entry.get("body"), f"{channel_id}.helpTopics[{topic_key}].body", errors)

    oem_guides = manifest.get("oemGuides", [])
    if not isinstance(oem_guides, list) or len(oem_guides) < 5:
        errors.append(f"{channel_id}: oemGuides must contain >= 5 entries")
    else:
        for guide in oem_guides:
            gid = guide.get("id", "?")
            validate_localized_map(guide.get("title"), f"{channel_id}.oemGuides[{gid}].title", errors)
            validate_localized_map(guide.get("summary"), f"{channel_id}.oemGuides[{gid}].summary", errors)
            validate_localized_map(guide.get("note"), f"{channel_id}.oemGuides[{gid}].note", errors)


def main() -> int:
    check = "--check" in sys.argv
    errors: list[str] = []
    if not CHANNELS_DIR.is_dir():
        print(f"ERROR: Missing directory {CHANNELS_DIR}", file=sys.stderr)
        return 1

    channel_entries: list[dict] = []
    latest_date = ""
    for ch_dir in sorted(p for p in CHANNELS_DIR.iterdir() if p.is_dir()):
        docs_file = ch_dir / "docs.json"
        if not docs_file.is_file():
            continue
        raw_bytes = docs_file.read_bytes()
        manifest = json.loads(raw_bytes.decode("utf-8"))
        ch_id = ch_dir.name
        validate_docs_manifest(manifest, ch_id, errors)

        target_ver = str(manifest.get("targetAppVersion", "")).strip()
        min_ver, max_ver = CHANNEL_RANGES.get(ch_id, (target_ver or "2.2.0", ""))
        updated_at = str(manifest.get("docsUpdatedAt", "")).strip()
        revision = int(manifest.get("docsRevision", 1))
        if updated_at > latest_date:
            latest_date = updated_at

        channel_entries.append({
            "channelId": ch_id,
            "minAppVersion": min_ver,
            "maxAppVersion": max_ver,
            "docsUrl": f"{RAW_BASE}/docs/channels/{ch_id}/docs.json",
            "sha256": sha256_bytes(raw_bytes),
            "docsUpdatedAt": updated_at,
            "docsRevision": revision,
        })

    if not channel_entries:
        errors.append("No channel docs.json files found under docs/channels/")

    if errors:
        for err in errors[:30]:
            print(f"ERR: {err}", file=sys.stderr)
        if len(errors) > 30:
            print(f"... and {len(errors) - 30} more errors", file=sys.stderr)
        return 1

    expected_index = {
        "schemaVersion": 2,
        "generatedAt": latest_date,
        "channels": channel_entries,
    }
    expected_text = json.dumps(expected_index, ensure_ascii=False, indent=2) + "\n"

    if check:
        if not INDEX_PATH.is_file():
            print("ERR: docs/index.json missing; run python tools/sync_docs.py", file=sys.stderr)
            return 1
        current_index = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
        if current_index != expected_index:
            print("ERR: docs/index.json is out of sync; run python tools/sync_docs.py", file=sys.stderr)
            return 1
        print(f"OK: {len(channel_entries)} docs channel(s) verified across {len(EXPECTED_LANGS)} languages.")
        return 0

    INDEX_PATH.write_text(expected_text, encoding="utf-8", newline="\n")
    print(f"Updated {INDEX_PATH} with {len(channel_entries)} channel(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
