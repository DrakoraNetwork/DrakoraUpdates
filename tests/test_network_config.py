import importlib.util
import json
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("network_config", ROOT / "tools/network_config.py")
CONFIG = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CONFIG)


class ConfigurationTests(unittest.TestCase):
    def test_published_candidate_verifies(self):
        CONFIG.verify(ROOT)

    def test_unsigned_edit_and_duplicate_keys_are_rejected(self):
        with self.assertRaises(ValueError):
            CONFIG.document(b'{"revision":1,"revision":2}')
        with tempfile.TemporaryDirectory(prefix="drakora-config-test-") as temporary:
            root = pathlib.Path(temporary)
            for name in ("network.json", "network.signed.json", "network-config.pub", "updates.json"):
                (root / name).write_bytes((ROOT / name).read_bytes())
            value = json.loads((root / "network.json").read_text())
            value["revision"] += 1
            (root / "network.json").write_text(json.dumps(value))
            with self.assertRaises(ValueError):
                CONFIG.verify(root)

    def test_operator_can_sign_and_verify_with_an_external_private_key(self):
        with tempfile.TemporaryDirectory(prefix="drakora-config-test-") as temporary:
            directory = pathlib.Path(temporary)
            root = directory / "public"
            root.mkdir()
            key = directory / "private.key"
            subprocess.run(["openssl", "genpkey", "-algorithm", "Ed25519", "-out", str(key)],
                           check=True, capture_output=True)
            key.chmod(0o600)
            public = subprocess.run(["openssl", "pkey", "-in", str(key), "-pubout", "-outform", "DER"],
                                    check=True, capture_output=True).stdout
            (root / "network-config.pub").write_bytes(public)
            (root / "network.json").write_bytes((ROOT / "network.json").read_bytes())
            CONFIG.sign(root, key)
            CONFIG.verify(root)
            key.chmod(0o644)
            with self.assertRaises(ValueError):
                CONFIG.sign(root, key)

    def test_invalid_endpoints_and_unapproved_downloads_are_rejected(self):
        for invalid in (0, 65536, True, "25598"):
            value = json.loads((ROOT / "network.json").read_text())
            value["addresses"][0]["ports"] = [invalid]
            with self.assertRaises(ValueError):
                CONFIG.validate(value)
        value = json.loads((ROOT / "network.json").read_text())
        value["releases"] = [{"loader": "fabric", "minecraft": "1.20.1", "version": "0.2.0",
                              "build": 1, "fileName": "PVelocity-Prom2-Patch-0.2.0.jar", "size": 1024,
                              "sha256": "a" * 64, "downloadUrl": "https://untrusted.invalid/v1/mod.jar",
                              "curseforgeUrl": value["curseforgeProject"] + "/files/12345"}]
        with self.assertRaises(ValueError):
            CONFIG.validate(value)

    def test_startup_only_release_is_excluded_from_legacy_feed(self):
        config = json.loads((ROOT / "network.json").read_text())
        name = "PVelocity-Prom2-Patch-0.3.1.jar"
        release = {"loader": "fabric", "minecraft": "1.20.1", "version": "0.3.1", "fileName": name,
                   "size": 1024, "sha256": "a" * 64,
                   "downloadUrl": config["downloadRoots"][0] + "prom2-0.3.1/" + name}
        legacy_name = "PVelocity-Prom2-Patch-0.2.12.jar"
        legacy = {**release, "version": "0.2.12", "fileName": legacy_name,
                  "downloadUrl": config["downloadRoots"][0] + "prom2-0.2.12/" + legacy_name,
                  "curseforgeUrl": config["curseforgeProject"] + "/files/12345"}
        release["startupOnly"] = True
        config["releases"] = [release, legacy]
        CONFIG.validate(config)
        self.assertEqual(CONFIG.legacy_feed(config), {"schemaVersion": 1, "releases": [legacy]})
        release["startupOnly"] = "true"
        with self.assertRaises(ValueError):
            CONFIG.validate(config)

    def test_russian_tunnel_requires_approved_distinct_endpoints(self):
        original = json.loads((ROOT / "network.json").read_text())
        CONFIG.validate(original)
        for field, value in [("relayHost", "203.0.113.99"), ("relayPort", 1),
                             ("countrySource", "https://example.com/trace"), ("entryHosts", ["other.example"])]:
            candidate = json.loads(json.dumps(original))
            candidate["russianTunnel"][field] = value
            with self.assertRaises(ValueError):
                CONFIG.validate(candidate)

    def test_ordered_relay_lists_default_and_validate(self):
        original = json.loads((ROOT / "network.json").read_text())
        desired = original["russianTunnel"]
        primary = {"id": "primary", "host": desired["relayHost"], "port": desired["relayPort"]}
        secondary = {"id": "secondary", "host": "203.0.113.88", "port": 25569}
        original["addresses"].append({"host": secondary["host"], "ports": [secondary["port"]]})
        for relays in ([primary, secondary], [secondary, primary], [secondary], []):
            desired.update(relays=relays, autoCountries=["RU", "KZ"], autoFallbackToDirect=True)
            CONFIG.validate(original)

        for key, invalid in (
            ("relays", [primary, {**primary, "id": "same-host"}]),
            ("relays", [primary, {**secondary, "id": "primary"}]),
            ("relays", [{**secondary, "port": 1}]),
            ("relays", [{**primary, "host": desired["directHost"], "port": desired["directPort"]}]),
            ("relays", None),
            ("autoCountries", ["RU", "RU"]),
            ("autoCountries", ["ru"]),
            ("autoFallbackToDirect", "true"),
        ):
            with self.subTest(key=key, invalid=invalid):
                candidate = json.loads(json.dumps(original))
                candidate["russianTunnel"][key] = invalid
                with self.assertRaises(ValueError):
                    CONFIG.validate(candidate)


if __name__ == "__main__":
    unittest.main()
