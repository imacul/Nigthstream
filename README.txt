NIGHTSTREAM — private offline streaming library

Requires Python 3.10+ and a modern browser. No pip packages, internet connection, cloud or account required.

Run from the project directory:
  python server.py
Open http://localhost:8000. Do not use python -m http.server; it cannot provide the library API.

Upload your own videos and optional cover. Files and playback metadata are stored in .nightstream/ beside server.py (ignored by Git). Keep that folder for backups; deleting it deletes your library. Earlier browser-stored files are not migrated automatically; import originals again. Server listens only on loopback. Keep it running while watching.

Next episode: for videos over 60 seconds, the countdown starts in the last 30 seconds (an estimated credits window, not actual credits detection). It lasts 8 seconds; click Next episode to skip immediately or Cancel to keep watching. End-of-video fallback covers short clips. Use the Fullscreen button in the player footer to retain the custom overlay in fullscreen; the browser's native video fullscreen may hide it.

MP4 with H.264/AAC is recommended; codec support depends on the browser. Large files use byte-range streaming, not an in-memory browser database.

Multi-season library: One card is displayed per series title (case/spacing insensitive). Open its Episodes dialog, use the season selector to switch between imported seasons, or choose Add new season to import another numbered season. Add episodes appends to the currently selected season. Episode order is determined by filename numbering/natural sorting and can be adjusted in the episode list. Duplicate season numbers are rejected before uploading. Each season keeps its existing JSON record, video IDs, episode positions, and last-watched information; there is no migration or re-import. At the last episode of a season, Next episode becomes Next season and autoplay uses the same eight-second up-next countdown to continue to Episode 1 of the next imported non-empty season. Previous also crosses back to the last episode of the previous available season. Missing or empty seasons are skipped, ambiguous duplicate season records require manual selection, and playback stops when no next episode is available. The autoplay preference and Cancel action remain respected; each episode retains its own watch position. Existing duplicate legacy records are shown separately in the selector and are never merged or removed automatically.

Optional regression test (requires Node.js, no dependencies): node tests/multi-season.test.js. The test uses simulated local library data and a mock DOM; it does not access real video files or watch history.

ZERO-COPY FOLDER IMPORT
1. Run python server.py and open http://localhost:8000.
2. Select Scan folder in the header. Paste an absolute folder path from File Explorer or Finder (for example, C:\Users\you\Videos or /home/you/Videos).
3. Scan, review the suggested titles, seasons, number of videos and skipped duplicates, then click Import linked videos. Nested folders are scanned automatically. S02E03, 2x03, Episode 3, and Season 2 folder naming conventions are supported. Unnumbered standalone videos are treated as individual movies. Naming is inferred from filenames/folders rather than online metadata; review the preview before importing.
4. Linked video records use tiny local JSON references instead of copying source media. The original videos must remain at their original paths, and browser codec support still applies. Deleting/removing a linked episode or season removes its metadata and link only, never the original source file. Existing uploaded videos, posters and watch progress are unchanged; copied uploads are still supported. If duplicate legacy season records match, scanning skips that ambiguous season instead of choosing one.
5. The scan is bounded (2,000 video files, 50,000 directory entries, 24 levels), skips hidden storage and redirected paths (symlinks/junctions), and expires after 10 minutes. Scan smaller subfolders if the preview reports a limit. The server remains bound to loopback; no cloud or network metadata lookup is used.

Automated tests: python -m unittest discover -s tests -p "test_*.py" (real HTTP requests against temporary test data, including linked byte-range playback and source-preserving deletion); node tests/multi-season.test.js (mocked frontend flows).
