"""Integration tests for the loopback HTTP server; uses temporary media only."""
import http.client
import json
import os
import tempfile
import threading
import unittest
import uuid
from pathlib import Path
from http.server import ThreadingHTTPServer

import server
from folder_scan import FolderScanner, atomic_json, identify


class FolderImportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_data, self.old_scanner = server.DATA, server.SCANNER
        self.root = Path(self.tmp.name)
        self.media = self.root / "Media"
        self.media.mkdir()
        server.DATA = self.root / "library"
        server.SCANNER = FolderScanner(server.DATA, server.LOCK)
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()
        server.DATA, server.SCANNER = self.old_data, self.old_scanner
        self.tmp.cleanup()

    def request(self, method, route, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.http.server_port, timeout=5)
        hdrs = {"Host": "localhost:8000", "Origin": "http://localhost:8000", **(headers or {})}
        if body is not None:
            body = json.dumps(body).encode()
            hdrs["Content-Type"] = "application/json"
        conn.request(method, route, body, headers=hdrs)
        response = conn.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        conn.close()
        return result

    def json_request(self, method, route, body=None, expected=200):
        code, _, raw = self.request(method, route, body)
        self.assertEqual(code, expected, raw)
        return json.loads(raw)

    def make(self, relative, content=b"0123456789"):
        path = self.media / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def test_link_import_range_resume_delete_and_rescan(self):
        old_id, old_ep = str(uuid.uuid4()), str(uuid.uuid4())
        original = {"id": old_id, "title": "Example Show", "season": 1, "created": 123,
                    "lastIndex": 0, "lastWatched": 456,
                    "episodes": [{"id": old_ep, "name": "Example.Show.S01E01.mp4", "position": 18, "duration": 100}]}
        atomic_json(server.DATA / "shows" / (old_id + ".json"), original)
        existing = server.location("videos", old_ep)
        existing.write_bytes(b"old copy")
        self.make("Example Show/Season 01/Example.Show.S01E01.mp4")
        linked_source = self.make("Example Show/Season 01/Example.Show.S01E02.mp4")
        duplicate_source = self.make("Example Show/Season 01/Example.Show.S01E02 (1).mp4")
        self.make("Example Show/Season 02/S02E01.mp4")
        self.make("Other.Movie.2024.1080p.mp4")
        self.make("notes.txt")
        self.make(".nightstream/internal.mp4")
        preview = self.json_request("POST", "/api/scan-folder", {"folder": str(self.media)})
        self.assertEqual(preview["found"], 5)
        self.assertEqual(preview["ready"], 3)
        self.assertEqual(preview["duplicates"], 2)
        self.assertEqual(len(self.json_request("GET", "/api/shows")), 1, "preview is non-mutating")
        result = self.json_request("POST", "/api/import-folder", {"token": preview["token"]})
        self.assertEqual(result["imported"], 3)
        records = self.json_request("GET", "/api/shows")
        self.assertEqual(len(records), 3)
        updated = next(s for s in records if s["id"] == old_id)
        self.assertEqual(updated["episodes"][0], original["episodes"][0])
        self.assertEqual(updated["lastWatched"], 456)
        self.assertEqual(updated["lastIndex"], 0)
        self.assertEqual(len(updated["episodes"]), 2)
        linked = updated["episodes"][1]
        self.assertTrue(linked["linked"])
        self.assertEqual(linked["name"], linked_source.name)
        self.assertEqual([p.name for p in (server.DATA / "videos").iterdir()], [old_ep], "no new video copies")
        self.assertEqual(len(list((server.DATA / "links").glob("*.json"))), 3)
        url = "/api/videos/" + linked["id"]
        status, headers, payload = self.request("GET", url, headers={"Range": "bytes=2-5"})
        self.assertEqual(status, 206)
        self.assertEqual(payload, b"2345")
        self.assertEqual(headers["Content-Range"], "bytes 2-5/10")
        self.assertEqual(headers["Content-Type"], "video/mp4")
        self.assertEqual(self.request("HEAD", url)[0], 200)
        self.assertEqual(self.request("GET", url, headers={"Range": "bytes=80-90"})[0], 416)
        again = self.json_request("POST", "/api/scan-folder", {"folder": str(self.media)})
        self.assertEqual(again["ready"], 0)
        self.assertEqual(again["duplicates"], 5)
        self.assertEqual(self.request("DELETE", url)[0], 409, "cannot remove an in-use link")
        updated["episodes"].pop()
        self.json_request("PUT", "/api/shows/" + old_id, updated)
        self.assertEqual(self.request("DELETE", url)[0], 200)
        self.assertEqual(self.request("GET", url)[0], 404)
        self.assertEqual(linked_source.read_bytes(), b"0123456789")
        self.assertEqual(duplicate_source.read_bytes(), b"0123456789")
        self.assertEqual(existing.read_bytes(), b"old copy")
        rescan = self.json_request("POST", "/api/scan-folder", {"folder": str(self.media)})
        self.assertEqual(rescan["ready"], 1)

    def test_missing_file_and_scan_token_validation(self):
        source = self.make("Show/Season 2/01 - Pilot.mp4")
        self.assertEqual(identify(source), ("Show", 2, 1))
        preview = self.json_request("POST", "/api/scan-folder", {"folder": str(self.media)})
        source.rename(source.with_name("02 - Moved.mp4"))
        result = self.json_request("POST", "/api/import-folder", {"token": preview["token"]})
        self.assertEqual((result["imported"], result["missing"]), (0, 1))
        self.json_request("POST", "/api/import-folder", {"token": preview["token"]}, expected=400)
        self.json_request("POST", "/api/scan-folder", {"folder": "relative"}, expected=400)
        server.DATA.mkdir(exist_ok=True)
        self.json_request("POST", "/api/scan-folder", {"folder": str(server.DATA)}, expected=400)
        self.assertEqual(self.request("POST", "/api/scan-folder", {"folder": str(self.media)}, {"Origin": "https://untrusted.example"})[0], 403)

    def test_symlink_and_moved_link_safety(self):
        original = self.make("Series/Season 01/S01E01.mp4")
        outside = self.root / "outside.mp4"
        outside.write_bytes(b"outside")
        try:
            (self.media / "escape.mp4").symlink_to(outside)
        except (OSError, NotImplementedError):
            pass
        preview = self.json_request("POST", "/api/scan-folder", {"folder": str(self.media)})
        self.assertEqual(preview["found"], 1)
        self.json_request("POST", "/api/import-folder", {"token": preview["token"]})
        linked = self.json_request("GET", "/api/shows")[0]["episodes"][0]
        moved = original.with_name("moved.mp4")
        original.rename(moved)
        self.assertEqual(self.request("GET", "/api/videos/" + linked["id"])[0], 404)
        try:
            original.symlink_to(outside)
            self.assertEqual(self.request("GET", "/api/videos/" + linked["id"])[0], 404)
        except (OSError, NotImplementedError):
            pass
        self.assertEqual(outside.read_bytes(), b"outside")

    def test_existing_duplicate_seasons_not_modified(self):
        records = []
        for title in ("Duplicate Show", "duplicate.show"):
            record = {"id": str(uuid.uuid4()), "title": title, "season": 1, "episodes": [], "created": 123}
            atomic_json(server.DATA / "shows" / (record["id"] + ".json"), record)
            records.append(record)
        self.make("Duplicate.Show.S01E01.mp4")
        preview = self.json_request("POST", "/api/scan-folder", {"folder": str(self.media)})
        self.assertEqual((preview["ready"], preview["conflicts"]), (0, 1))
        imported = self.json_request("POST", "/api/import-folder", {"token": preview["token"]})
        self.assertEqual(imported["imported"], 0)
        self.assertCountEqual(self.json_request("GET", "/api/shows"), records)


if __name__ == "__main__":
    unittest.main()
