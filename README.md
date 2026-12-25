# NightStream

**Your personal video library, offline.**

NightStream is a lightweight, local-first media library for watching movies and TV series you already have on your computer. It gives your existing files a streaming-style interface without requiring an account, a cloud service, or a third-party Python package.

![NightStream home screen with featured series and resume controls](docs/screenshots/home.webp)

## Features

- **Offline playback:** Run the local server and watch your own video files without an internet connection.
- **Zero-copy folder scanning:** Import existing media directories recursively without duplicating large video files. Preview detected titles and seasons before importing.
- **Multi-season series:** Group seasons under one series, add new seasons or episodes, automatically order numbered episodes, and reorder or remove individual episodes.
- **Continue watching:** Resume each episode from its saved position, with independent progress across seasons.
- **Cross-season autoplay:** Continue from a season finale to the next available season, with a cancellable up-next countdown.
- **Fullscreen player:** Custom playback controls, seeking, volume, and next/previous episode navigation.
- **Local library management:** Search titles, upload videos, and choose your own cover artwork.

## Screenshots

### Library and watch progress

![NightStream library showing separate series and continue-watching progress](docs/screenshots/library.webp)

### Fullscreen player

![Fullscreen player with playback controls and previous-season navigation](docs/screenshots/player.webp)

Screenshots illustrate the app using a personal media library. No TV episodes or playable video files are bundled. Third-party artwork and video frames visible in the screenshots belong to their respective rights holders and are not covered by the project's software license. Use media you have permission to access.

## Quick start

**Requirements:** Python 3.10 or newer and a modern web browser. No pip installation or Node.js is needed to run NightStream.

```sh
git clone https://github.com/imacul/Nigthstream.git
cd Nigthstream
python server.py
```

If your system uses `python3` instead of `python`, run `python3 server.py`.

Open [http://localhost:8000](http://localhost:8000) in your browser. Keep the terminal running while you watch.

## Build your library

### Import an existing folder (recommended)

1. Click **Scan folder** in the header.
2. Paste the absolute path to a folder on your computer, such as `C:\Users\you\Videos` or `/home/you/Videos`.
3. Review detected titles, seasons, episodes, and skipped duplicates.
4. Click **Import linked videos**.

NightStream recognizes conventions such as `S02E03`, `2x03`, and numbered episodes inside `Season 2` folders. It infers titles from filenames and directory names, not an online metadata service.

Linked media stays at its original location. Moving or renaming the original file can break its link. Removing a linked episode from NightStream does **not** delete the original video.

### Upload videos

Select **+ Upload** to create a movie or series and optionally add cover art. Uploaded media is copied into NightStream's local storage. Open a series' **Episodes** dialog to add seasons or more episodes, change the order, or remove an episode.

## Playback and storage

- MP4 with H.264 video and AAC audio is recommended. Other containers and codecs depend on your browser's native support; NightStream does not transcode video.
- Video is served using HTTP byte ranges for seeking.
- The player offers an eight-second autoplay countdown. For videos longer than 60 seconds it uses the last 30 seconds as an estimated credits window, not actual credits detection.
- Library records, uploaded video copies, covers, linked-file references, and watch history live in `.nightstream/`. This directory is ignored by Git. Back it up to preserve your library; also back up any linked source videos separately.
- The server listens on loopback only. It is designed for local personal use, not public hosting or authenticated multi-user access.

## Tech stack

- Python standard-library HTTP server
- Vanilla JavaScript, HTML and CSS
- Local JSON metadata and filesystem storage

## Tests

```sh
python -m unittest discover -s tests -p "test_*.py"
node tests/multi-season.test.js
```

Node.js is optional and only required for the frontend regression test. Tests use temporary data or mock browser state rather than your personal video library.

See [README.txt](README.txt) for additional implementation details and folder-scanning limits.

## Feedback

NightStream is an early-stage project. Bug reports, feature suggestions, and contributions are welcome through [GitHub Issues](https://github.com/imacul/Nigthstream/issues).

## License

NightStream's source code and original documentation are available under the [MIT License](LICENSE). Third-party media, artwork and video frames shown in screenshots are excluded.
