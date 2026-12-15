import hashlib
import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("sync_staff_roster", ROOT / "tools/sync_staff_roster.py")
SYNC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SYNC)


class SyncStaffRosterTests(unittest.TestCase):
    def test_hashing_normalizes_case_and_dashes(self):
        u1 = SYNC.hash_uuid("EE31040D-A3C6-4612-B0C2-8E1C60AA7EEC")
        u2 = SYNC.hash_uuid("ee31040da3c64612b0c28e1c60aa7eec")
        self.assertEqual(u1, u2)
        self.assertEqual(u1, hashlib.sha256(b"ee31040da3c64612b0c28e1c60aa7eec").hexdigest())

        n1 = SYNC.hash_username("EnVyOnMyMind")
        n2 = SYNC.hash_username("envyonmymind")
        self.assertEqual(n1, n2)
        self.assertEqual(n1, hashlib.sha256(b"name:envyonmymind").hexdigest())

    def test_cli_updates_catalog_without_plaintext_leak(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            catalog_path = tdir / "catalog.json"
            catalog_path.write_text((ROOT / "network.json").read_text(encoding="utf-8"), encoding="utf-8")
            players_path = tdir / "players.json"
            players_path.write_text(json.dumps([
                {"uuid": "ee31040d-a3c6-4612-b0c2-8e1c60aa7eec", "username": "EnVyOnMyMind"},
                {"uuid": "ee31040da3c64612b0c28e1c60aa7eec", "username": "envyonmymind"},
                {"uuid": "390cf880-54d5-4ea5-b50d-8a84eab9b1c8", "username": "alphine"},
            ]), encoding="utf-8")
            rc = SYNC.main(["--catalog", str(catalog_path), "--input-json", str(players_path)])
            self.assertEqual(rc, 0)
            rendered = catalog_path.read_text(encoding="utf-8")
            self.assertNotIn("envyonmymind", rendered.lower())
            self.assertNotIn("alphine", rendered.lower())
            self.assertNotIn("ee31040d", rendered.lower())
            parsed = json.loads(rendered)
            self.assertEqual(len(parsed["staffPack"]["matchUuidHashes"]), 2)
            self.assertEqual(len(parsed["staffPack"]["matchNameHashes"]), 2)


if __name__ == "__main__":
    unittest.main()
