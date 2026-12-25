NIGHTSTREAM — private offline streaming library

Requires Python 3.10+ and a modern browser. No pip packages, internet connection, cloud or account required.

Run from the project directory:
  python server.py
Open http://localhost:8000. Do not use python -m http.server; it cannot provide the library API.

Upload your own videos and optional cover. Files and playback metadata are stored in .nightstream/ beside server.py (ignored by Git). Keep that folder for backups; deleting it deletes your library. Earlier browser-stored files are not migrated automatically; import originals again. Server listens only on loopback. Keep it running while watching.

Next episode: for videos over 60 seconds, the countdown starts in the last 30 seconds (an estimated credits window, not actual credits detection). It lasts 8 seconds; click Next episode to skip immediately or Cancel to keep watching. End-of-video fallback covers short clips. Use the Fullscreen button in the player footer to retain the custom overlay in fullscreen; the browser's native video fullscreen may hide it.

MP4 with H.264/AAC is recommended; codec support depends on the browser. Large files use byte-range streaming, not an in-memory browser database.

Multi-season library: One card is displayed per series title (case/spacing insensitive). Open its Episodes dialog, use the season selector to switch between imported seasons, or choose Add new season to import another numbered season. Add episodes appends to the currently selected season. Episode order is determined by filename numbering/natural sorting and can be adjusted in the episode list. Duplicate season numbers are rejected before uploading. Each season keeps its existing JSON record, video IDs, episode positions, and last-watched information; there is no migration or re-import. The Next episode button and autoplay still stop at the end of the selected season. Existing duplicate legacy records are shown separately in the selector and are never merged or removed automatically.

Optional regression test (requires Node.js, no dependencies): node tests/multi-season.test.js. The test uses simulated local library data and a mock DOM; it does not access real video files or watch history.
