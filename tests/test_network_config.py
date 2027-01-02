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
        download_root = config.setdefault(
            "downloadRoots", ["https://github.com/DrakoraNetwork/DrakoraUpdates/releases/download/"]
        )[0]
        name = "PVelocity-Prom2-Patch-0.3.1.jar"
        release = {"loader": "fabric", "minecraft": "1.20.1", "version": "0.3.1", "fileName": name,
                   "size": 1024, "sha256": "a" * 64,
                   "downloadUrl": download_root + "prom2-0.3.1/" + name}
        legacy_name = "PVelocity-Prom2-Patch-0.2.12.jar"
        legacy = {**release, "version": "0.2.12", "fileName": legacy_name,
                  "downloadUrl": download_root + "prom2-0.2.12/" + legacy_name,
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

    def test_neoforge_1_21_1_atm10_release_target(self):
        config = json.loads((ROOT / "network.json").read_text())
        download_root = config.setdefault(
            "downloadRoots", ["https://github.com/DrakoraNetwork/DrakoraUpdates/releases/download/"]
        )[0]
        name = "PVelocity-ATM10-Patch-0.3.2.jar"
        release = {
            "loader": "neoforge",
            "minecraft": "1.21.1",
            "version": "0.3.2",
            "build": 2026121401,
            "fileName": name,
            "size": 615993,
            "sha256": "162c9680f53260e4689988fdbb84d7a8653a058ead651b23eb467dd8967cbdec",
            "downloadUrl": download_root + "pvelocity-0.3.2-2026121401/" + name,
            "startupOnly": True,
        }
        config["releases"] = [release]
        CONFIG.validate(config)

        wrong_mc = {**release, "minecraft": "1.20.1"}
        with self.assertRaises(ValueError):
            CONFIG.validate({**config, "releases": [wrong_mc]})

        wrong_prefix = {**release, "fileName": "PVelocity-RH-Patch-0.3.2.jar"}
        with self.assertRaises(ValueError):
            CONFIG.validate({**config, "releases": [wrong_prefix]})

    def test_forge_overstars_coexists_with_forge_rh_release_target(self):
        config = json.loads((ROOT / "network.json").read_text())
        download_root = config.setdefault(
            "downloadRoots", ["https://github.com/DrakoraNetwork/DrakoraUpdates/releases/download/"]
        )[0]
        rh_name = "PVelocity-RH-Patch-0.3.6.jar"
        overstars_name = "PVelocity-OverStars-Patch-0.3.6.jar"
        rh_release = {
            "loader": "forge",
            "minecraft": "1.20.1",
            "version": "0.3.6",
            "build": 2026122601,
            "fileName": rh_name,
            "size": 1024,
            "sha256": "a" * 64,
            "downloadUrl": download_root + "pvelocity-0.3.6-2026122601/" + rh_name,
            "startupOnly": True,
        }
        overstars_release = {
            "loader": "forge-overstars",
            "minecraft": "1.20.1",
            "version": "0.3.6",
            "build": 2026122601,
            "fileName": overstars_name,
            "size": 2048,
            "sha256": "b" * 64,
            "downloadUrl": download_root + "pvelocity-0.3.6-2026122601/" + overstars_name,
            "startupOnly": True,
        }
        config["releases"] = [rh_release, overstars_release]
        CONFIG.validate(config)
        self.assertEqual(CONFIG.legacy_feed(config), {"schemaVersion": 1, "releases": []})

        wrong_prefix = {**overstars_release, "fileName": rh_name}
        with self.assertRaises(ValueError):
            CONFIG.validate({**config, "releases": [wrong_prefix]})

    def test_staff_pack_validation_and_backwards_compatibility(self):
        config = json.loads((ROOT / "network.json").read_text())
        download_root = config.setdefault(
            "downloadRoots", ["https://github.com/DrakoraNetwork/DrakoraUpdates/releases/download/"]
        )[0]
        staff_name = "DrakoraStaffClient-NeoForge-0.2.0.jar"
        config["staffPack"] = {
            "schemaVersion": 1,
            "matchUuidHashes": ["a" * 64],
            "matchNameHashes": ["b" * 64],
            "releases": [
                {
                    "loader": "neoforge",
                    "minecraft": "1.21.1",
                    "version": "0.2.0",
                    "build": 2026121501,
                    "fileName": staff_name,
                    "size": 28 * 1024 * 1024,
                    "sha256": "c" * 64,
                    "downloadUrl": download_root + "staffclient-0.2.0-2026121501/" + staff_name,
                }
            ],
        }
        CONFIG.validate(config)
        self.assertNotIn("staffPack", CONFIG.legacy_feed(config))

        bad_size = json.loads(json.dumps(config))
        bad_size["staffPack"]["releases"][0]["size"] = 65 * 1024 * 1024
        with self.assertRaises(ValueError):
            CONFIG.validate(bad_size)

        bad_hash = json.loads(json.dumps(config))
        bad_hash["staffPack"]["matchUuidHashes"] = ["NOT_HEX"]
        with self.assertRaises(ValueError):
            CONFIG.validate(bad_hash)

    def test_retired_github_jar_catalog_allows_omitted_download_roots_and_staff_pack(self):
        config = json.loads((ROOT / "network.json").read_text())
        config.pop("downloadRoots", None)
        config.pop("downloadRedirectHosts", None)
        config.pop("staffPack", None)
        config["releases"] = []
        CONFIG.validate(config)
        self.assertEqual(CONFIG.legacy_feed(config), {"schemaVersion": 1, "releases": []})

        with_release = json.loads(json.dumps(config))
        with_release["releases"] = [
            {
                "loader": "fabric",
                "minecraft": "1.20.1",
                "version": "0.3.6",
                "build": 2027010202,
                "fileName": "PVelocity-Prom2-Patch-0.3.6.jar",
                "size": 1024,
                "sha256": "a" * 64,
                "downloadUrl": "https://github.com/DrakoraNetwork/DrakoraUpdates/releases/download/pvelocity-0.3.6-2027010202/PVelocity-Prom2-Patch-0.3.6.jar",
                "startupOnly": True,
            }
        ]
        with self.assertRaises(ValueError):
            CONFIG.validate(with_release)

        with_staff_release = json.loads(json.dumps(config))
        with_staff_release["staffPack"] = {
            "schemaVersion": 1,
            "matchUuidHashes": ["a" * 64],
            "matchNameHashes": ["b" * 64],
            "releases": [
                {
                    "loader": "neoforge",
                    "minecraft": "1.21.1",
                    "version": "0.2.3",
                    "build": 2026121501,
                    "fileName": "DrakoraStaffClient-NeoForge-0.2.3.jar",
                    "size": 1024,
                    "sha256": "c" * 64,
                    "downloadUrl": "https://github.com/DrakoraNetwork/DrakoraUpdates/releases/download/drakorastaffclient-0.2.3-2026121501/DrakoraStaffClient-NeoForge-0.2.3.jar",
                }
            ],
        }
        with self.assertRaises(ValueError):
            CONFIG.validate(with_staff_release)


if __name__ == "__main__":
    unittest.main()
