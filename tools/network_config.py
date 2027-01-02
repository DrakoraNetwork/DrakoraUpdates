#!/usr/bin/env python3
"""Validate, sign, and verify public Drakora client configuration."""

import argparse
import base64
import ipaddress
import json
import pathlib
import re
import subprocess
import tempfile
import urllib.parse

MAX_BYTES = 256 * 1024
MAX_STAFF_BYTES = 64 * 1024 * 1024
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})")
DOMAIN = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+")
SHA256_LOWER = re.compile(r"[a-f0-9]{64}")

PATCH_PREFIXES = {
    ("forge", "1.20.1"): "PVelocity-RH-Patch-",
    ("forge-overstars", "1.20.1"): "PVelocity-OverStars-Patch-",
    ("fabric", "1.20.1"): "PVelocity-Prom2-Patch-",
    ("neoforge", "1.21.1"): "PVelocity-ATM10-Patch-",
}

STAFF_PREFIXES = {
    ("forge", "1.20.1"): "DrakoraStaffClient-Forge-",
    ("fabric", "1.20.1"): "DrakoraStaffClient-Fabric-",
    ("neoforge", "1.21.1"): "DrakoraStaffClient-NeoForge-",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def document(data):
    require(len(data) <= MAX_BYTES, "Configuration exceeds size limit")
    result = json.loads(data.decode("utf-8"), object_pairs_hook=pairs,
                        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Invalid JSON number")))
    structure(result, 0, [4096])
    return result


def structure(value, depth, remaining):
    remaining[0] -= 1
    require(depth <= 24 and remaining[0] >= 0, "JSON structure exceeds limits")
    if isinstance(value, dict):
        for key, item in value.items():
            require(len(key.encode("utf-16-le")) // 2 <= 128, "JSON key exceeds limit")
            structure(item, depth + 1, remaining)
    elif isinstance(value, list):
        for item in value:
            structure(item, depth + 1, remaining)
    elif isinstance(value, str):
        require(len(value.encode("utf-16-le")) // 2 <= 192 * 1024, "JSON string exceeds limit")
    elif type(value) in (int, float):
        require(len(str(value)) <= 32, "JSON number exceeds limit")


def integer(value, minimum, maximum):
    require(type(value) is int and minimum <= value <= maximum, "Integer outside allowed range")
    return value


def domain(value):
    require(isinstance(value, str) and len(value) <= 253 and DOMAIN.fullmatch(value.lower())
            and not re.fullmatch(r"[0-9.]+", value), "Invalid public domain")
    return value.lower()


def https(value):
    require(isinstance(value, str) and len(value) <= 2048, "Invalid HTTPS URL")
    uri = urllib.parse.urlsplit(value)
    require(uri.scheme == "https" and uri.hostname and uri.port is None and uri.username is None
            and uri.password is None and not uri.query and not uri.fragment and "/../" not in uri.path
            and "/./" not in uri.path, "Expected a public HTTPS URL")
    domain(uri.hostname)
    return uri


def sequence(root, name, maximum, empty=False):
    values = root.get(name)
    require(isinstance(values, list) and (empty or len(values) > 0) and len(values) <= maximum,
            "Invalid " + name)
    return values


def validate_release_entry(release, prefixes, max_size, downloads):
    require(isinstance(release, dict), "Invalid release")
    prefix = prefixes.get((release.get("loader"), release.get("minecraft")))
    require(prefix is not None, "Unsupported release target")
    version = release.get("version")
    require(isinstance(version, str) and VERSION.fullmatch(version), "Invalid release version")
    require(release.get("fileName") == prefix + version + ".jar", "Wrong release filename")
    integer(release.get("size"), 1, max_size)
    integer(release.get("build", 0), 0, 9223372036854775807)
    require(isinstance(release.get("sha256"), str) and re.fullmatch(r"[a-fA-F0-9]{64}", release["sha256"]),
            "Invalid checksum")
    uri = https(release["downloadUrl"])
    allowed = False
    for root_uri in downloads:
        if uri.hostname == root_uri.hostname and uri.path.startswith(root_uri.path) and "%" not in uri.path:
            suffix = uri.path[len(root_uri.path):].split("/")
            allowed |= (len(suffix) == 2 and re.fullmatch(r"[A-Za-z0-9._-]{1,128}", suffix[0])
                        and suffix[0] not in (".", "..") and suffix[1] == release["fileName"])
    require(allowed, "Release download is outside signed download roots")


def validate_hash_list(values, label):
    require(len(set(values)) == len(values), "Duplicate " + label)
    for item in values:
        require(isinstance(item, str) and SHA256_LOWER.fullmatch(item), "Invalid " + label)


def validate(root):
    require(isinstance(root, dict), "Expected configuration object")
    integer(root.get("schemaVersion"), 1, 1)
    integer(root.get("revision"), 1, 9223372036854775807)
    domains = [domain(value) for value in sequence(root, "domains", 32)]
    require(len(set(domains)) == len(domains), "Duplicate network domain")
    addresses = set()
    for value in sequence(root, "addresses", 128):
        require(isinstance(value, dict), "Invalid network endpoint")
        host = str(ipaddress.ip_address(value["host"]))
        require(host not in addresses, "Duplicate network address")
        addresses.add(host)
        ports = sequence(value, "ports", 32)
        for port in ports:
            integer(port, 1, 65535)
        require(len(set(ports)) == len(ports), "Duplicate endpoint port")
    tunnel = root.get("russianTunnel")
    if tunnel is not None:
        require(isinstance(tunnel, dict), "Invalid Russian tunnel configuration")
        source = https(tunnel.get("countrySource"))
        require(source.hostname == "drakora.org" and source.path == "/cdn-cgi/trace", "Unexpected country lookup service")
        endpoints = {str(ipaddress.ip_address(value["host"])): set(value["ports"]) for value in root["addresses"]}
        direct = str(ipaddress.ip_address(tunnel.get("directHost")))
        relay = str(ipaddress.ip_address(tunnel.get("relayHost")))
        direct_port = integer(tunnel.get("directPort"), 1, 65535)
        relay_port = integer(tunnel.get("relayPort"), 1, 65535)
        require(direct_port in endpoints.get(direct, set()) and relay_port in endpoints.get(relay, set())
                and (direct, direct_port) != (relay, relay_port), "Tunnel endpoints must be distinct approved addresses")
        hosts = [domain(value) for value in sequence(tunnel, "entryHosts", 8)]
        require(len(hosts) == len(set(hosts)) and all(any(host == base or host.endswith("." + base)
                for base in domains) for host in hosts), "Invalid tunnel entry host")
    for value in sequence(root, "configurationSources", 4):
        https(value)
    downloads = []
    if "downloadRoots" in root:
        downloads = [https(value) for value in sequence(root, "downloadRoots", 8)]
        require(all(uri.path.endswith("/") and "%" not in uri.path for uri in downloads), "Invalid download root")
    if "downloadRedirectHosts" in root:
        for value in sequence(root, "downloadRedirectHosts", 8):
            domain(value)
    project = https(root["curseforgeProject"])
    require(project.hostname == "www.curseforge.com" and re.fullmatch(r"/minecraft/mc-mods/[a-z0-9-]+", project.path),
            "Invalid CurseForge project")
    for release in sequence(root, "releases", 128, empty=True):
        validate_release_entry(release, PATCH_PREFIXES, 8 * 1024 * 1024, downloads)
        startup_only = release.get("startupOnly", False)
        require(type(startup_only) is bool, "Invalid startup-only release flag")
        if startup_only:
            require("curseforgeUrl" not in release, "Startup-only releases are distributed through GitHub")
        else:
            uri = https(release["curseforgeUrl"])
            require(uri.hostname == project.hostname and re.fullmatch(re.escape(project.path) + r"/files/[1-9][0-9]*", uri.path),
                    "Release must link to the selected CurseForge project")
    staff_pack = root.get("staffPack")
    if staff_pack is not None:
        require(isinstance(staff_pack, dict), "Invalid staff pack configuration")
        integer(staff_pack.get("schemaVersion"), 1, 1)
        validate_hash_list(sequence(staff_pack, "matchUuidHashes", 256, empty=True), "staff UUID hash")
        validate_hash_list(sequence(staff_pack, "matchNameHashes", 256, empty=True), "staff name hash")
        for release in sequence(staff_pack, "releases", 32, empty=True):
            validate_release_entry(release, STAFF_PREFIXES, MAX_STAFF_BYTES, downloads)
    return root


def legacy_feed(config):
    releases = [release for release in config["releases"] if not release.get("startupOnly", False)]
    return {"schemaVersion": 1, "releases": releases}


def verify(root):
    payload = (root / "network.json").read_bytes()
    require(len(payload) <= 128 * 1024, "Signed payload exceeds size limit")
    config = validate(document(payload))
    envelope = document((root / "network.signed.json").read_bytes())
    integer(envelope.get("schemaVersion"), 1, 1)
    require(base64.b64decode(envelope["payload"], validate=True) == payload, "Signed payload differs from network.json")
    signature = base64.b64decode(envelope["signature"], validate=True)
    require(len(signature) == 64, "Invalid Ed25519 signature size")
    with tempfile.TemporaryDirectory(prefix="drakora-config-verify-") as temporary:
        path = pathlib.Path(temporary)
        (path / "payload").write_bytes(payload)
        (path / "signature").write_bytes(signature)
        subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-keyform", "DER", "-inkey",
                        str(root / "network-config.pub"), "-rawin", "-in", str(path / "payload"),
                        "-sigfile", str(path / "signature")], check=True, capture_output=True)
    require(document((root / "updates.json").read_bytes()) == legacy_feed(config),
            "Legacy feed does not match the signed release catalog")


def sign(root, key):
    require(key.is_file() and not key.is_symlink() and key.stat().st_mode & 0o077 == 0,
            "Signing key must be a private file")
    require(not key.resolve().is_relative_to(root.resolve()), "Keep the private signing key outside this repository")
    payload = (root / "network.json").read_bytes()
    require(len(payload) <= 128 * 1024, "Signed payload exceeds size limit")
    config = validate(document(payload))
    public = subprocess.run(["openssl", "pkey", "-in", str(key), "-pubout", "-outform", "DER"],
                            check=True, capture_output=True).stdout
    require(public == (root / "network-config.pub").read_bytes(), "Signing key does not match the client trust key")
    signature = subprocess.run(["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", str(key),
                                "-in", str(root / "network.json")], check=True, capture_output=True).stdout
    envelope = {"schemaVersion": 1, "payload": base64.b64encode(payload).decode("ascii"),
                "signature": base64.b64encode(signature).decode("ascii")}
    (root / "network.signed.json").write_text(json.dumps(envelope, indent=2) + "\n")
    (root / "updates.json").write_text(json.dumps(legacy_feed(config), indent=2) + "\n")
    verify(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("verify", "sign"))
    parser.add_argument("--root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parents[1])
    parser.add_argument("--key", type=pathlib.Path)
    arguments = parser.parse_args()
    if arguments.command == "sign":
        require(arguments.key is not None, "Signing requires --key")
        sign(arguments.root, arguments.key)
    else:
        verify(arguments.root)
    print("Configuration signature and release catalog verified.")


if __name__ == "__main__":
    main()
