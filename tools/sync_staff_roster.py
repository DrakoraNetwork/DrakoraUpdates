#!/usr/bin/env python3
"""Sync hashed staff UUID/username match lists into the DrakoraUpdates catalog."""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys

DEFAULT_GROUPS = (
    "founder",
    "admin",
    "manager",
    "srmoderator",
    "moderator",
    "jrmoderator",
    "helper",
    "builder",
    "packdev",
    "packdevelopers",
)

UUID32_RE = re.compile(r"[0-9a-f]{32}")
USERNAME_RE = re.compile(r"[A-Za-z0-9_]{1,16}")


def normalize_uuid(raw: str) -> str:
    cleaned = raw.strip().replace("-", "").lower()
    if not UUID32_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid Minecraft UUID: {raw!r}")
    return cleaned


def hash_uuid(raw: str) -> str:
    return hashlib.sha256(normalize_uuid(raw).encode("utf-8")).hexdigest()


def hash_username(raw: str) -> str:
    cleaned = raw.strip()
    if not USERNAME_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid Minecraft username: {raw!r}")
    return hashlib.sha256(("name:" + cleaned.lower()).encode("utf-8")).hexdigest()


def build_hashes(records: list[tuple[str | None, str | None]]) -> tuple[list[str], list[str]]:
    uuid_hashes: set[str] = set()
    name_hashes: set[str] = set()
    for uuid_val, name_val in records:
        if uuid_val and uuid_val.strip():
            uuid_hashes.add(hash_uuid(uuid_val))
        if name_val and name_val.strip():
            name_hashes.add(hash_username(name_val))
    return sorted(uuid_hashes), sorted(name_hashes)


def query_mariadb(defaults_file: pathlib.Path, database: str, groups: tuple[str, ...]) -> list[tuple[str | None, str | None]]:
    for g in groups:
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", g):
            raise ValueError(f"Invalid LuckPerms group name: {g!r}")
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", database):
        raise ValueError(f"Invalid database name: {database!r}")
    if not groups:
        return []
    perms = ",".join(f"'group.{g.lower()}'" for g in groups)
    sql = (
        f"SELECT DISTINCT p.uuid, p.username "
        f"FROM `{database}`.luckperms_players p "
        f"JOIN `{database}`.luckperms_user_permissions up ON p.uuid = up.uuid "
        f"WHERE up.value = 1 AND (up.expiry = 0 OR up.expiry > UNIX_TIMESTAMP()) "
        f"AND up.permission IN ({perms}) "
        f"ORDER BY p.uuid;"
    )
    out = subprocess.check_output(
        ["mariadb", f"--defaults-extra-file={defaults_file}", "-N", "-B", "-e", sql],
        text=True,
        timeout=30,
    )
    records: list[tuple[str | None, str | None]] = []
    for line in out.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        uuid_val = parts[0] if len(parts) > 0 else None
        name_val = parts[1] if len(parts) > 1 else None
        records.append((uuid_val, name_val))
    return records


def load_json_records(path: pathlib.Path) -> list[tuple[str | None, str | None]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Expected JSON list of player objects")
    out: list[tuple[str | None, str | None]] = []
    for entry in data:
        if not isinstance(entry, dict):
            raise ValueError("Expected object entry in staff JSON")
        out.append((entry.get("uuid"), entry.get("username")))
    return out


def update_catalog_data(catalog: dict, uuid_hashes: list[str], name_hashes: list[str]) -> dict:
    updated = json.loads(json.dumps(catalog))
    staff_pack = updated.get("staffPack")
    if not isinstance(staff_pack, dict):
        staff_pack = {"schemaVersion": 1, "matchUuidHashes": [], "matchNameHashes": [], "releases": []}
    staff_pack["schemaVersion"] = 1
    staff_pack["matchUuidHashes"] = uuid_hashes
    staff_pack["matchNameHashes"] = name_hashes
    staff_pack.setdefault("releases", [])
    updated["staffPack"] = staff_pack
    return updated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=pathlib.Path, required=True)
    parser.add_argument("--defaults-file", type=pathlib.Path)
    parser.add_argument("--database", default="s5_luckperms")
    parser.add_argument("--groups", default=",".join(DEFAULT_GROUPS))
    parser.add_argument("--input-json", type=pathlib.Path)
    parser.add_argument("--output", type=pathlib.Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    if bool(args.defaults_file) == bool(args.input_json):
        raise SystemExit("Provide exactly one of --defaults-file or --input-json")

    groups = tuple(g.strip() for g in args.groups.split(",") if g.strip())
    if args.input_json:
        records = load_json_records(args.input_json)
    else:
        records = query_mariadb(args.defaults_file, args.database, groups)

    uuid_hashes, name_hashes = build_hashes(records)
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    updated = update_catalog_data(catalog, uuid_hashes, name_hashes)

    # Validate against network_config.validate
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import network_config
    network_config.validate(updated)

    dest = args.output or args.catalog
    if args.dry_run:
        print(f"Dry-run: {len(uuid_hashes)} UUID hashes, {len(name_hashes)} name hashes for {dest}")
    else:
        dest.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8")
        print(f"Updated {dest}: {len(uuid_hashes)} UUID hashes, {len(name_hashes)} name hashes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
