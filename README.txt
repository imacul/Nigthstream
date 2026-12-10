NIGHTSTREAM — private offline streaming library

Requires Python 3.10+ and a modern browser. No pip packages, internet connection, cloud or account required.

Run from the project directory:
  python server.py
Open http://localhost:8000. Do not use python -m http.server; it cannot provide the library API.

Upload your own videos and optional cover. Files and playback metadata are stored in .nightstream/ beside server.py (ignored by Git). Keep that folder for backups; deleting it deletes your library. Earlier browser-stored files are not migrated automatically; import originals again. Server listens only on loopback. Keep it running while watching.

Next episode: for videos over 60 seconds, the countdown starts in the last 30 seconds (an estimated credits window, not actual credits detection). It lasts 8 seconds; click Next episode to skip immediately or Cancel to keep watching. End-of-video fallback covers short clips. Use the Fullscreen button in the player footer to retain the custom overlay in fullscreen; the browser's native video fullscreen may hide it.

MP4 with H.264/AAC is recommended; codec support depends on the browser. Large files use byte-range streaming, not an in-memory browser database.
