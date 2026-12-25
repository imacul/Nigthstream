"""Local folder discovery and read-only video links (standard library only)."""
import json
import os
import re
import stat
import tempfile
import time
import uuid
from collections import defaultdict
from pathlib import Path

VIDEO_TYPES = {
    ".mp4": "video/mp4", ".m4v": "video/mp4", ".mkv": "video/x-matroska",
    ".webm": "video/webm", ".mov": "video/quicktime", ".avi": "video/x-msvideo",
    ".mpg": "video/mpeg", ".mpeg": "video/mpeg", ".ogv": "video/ogg",
    ".ts": "video/mp2t", ".wmv": "video/x-ms-wmv",
}
EPISODE = re.compile(r"(?i)(?<![a-z0-9])s(\d{1,3})[ ._-]*e(\d{1,4})(?!\d)|(?<![a-z0-9])(\d{1,3})x(\d{1,4})(?!\d)")
EP_ONLY = re.compile(r"(?i)(?<![a-z0-9])(?:episode|ep|e)[ ._-]*(\d{1,4})(?!\d)")
SEASON_FOLDER = re.compile(r"(?i)^(?:(.+?)[ ._-]+)?(?:season|s)[ ._-]*(\d{1,3})$")
TECH_TAG = re.compile(r"(?i)[ ._-](?:480p|720p|1080p|2160p|4k|bluray|brrip|webrip|web[- .]?dl|hdtv|x264|x265|hevc|h264|h265|remux)(?:[ ._-]|$)")
MAX_FILES = 2000
MAX_ENTRIES = 50000
MAX_DEPTH = 24
SCAN_TTL = 600


def clean_title(text):
    return re.sub(r"\s+", " ", re.sub(r"[._]+", " ", text)).strip(" -")


def series_key(text):
    return clean_title(str(text)).casefold()


def natural(text):
    return tuple((0, int(p)) if p.isdigit() else (1, p.casefold()) for p in re.split(r"(\d+)", str(text)))


def name_key(value):
    return re.sub(r"\s*\(\d+\)(?=\.[^.]+$)", "", value).casefold()


def path_key(path):
    return os.path.normcase(str(path))


def within(path, root):
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def is_redirect(path):
    """Skip symlinks, Windows junctions and other reparse points during discovery."""
    try:
        info = path.lstat()
        return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)
    except OSError:
        return True


def identify(path):
    stem = path.stem
    folder = next(((parent, match) for parent in path.parents
                   if (match := SEASON_FOLDER.fullmatch(parent.name)) and int(match[2]) > 0), None)
    if folder:
        parent, match = folder
        fallback_title = clean_title(match[1] or parent.parent.name)
        fallback_season = int(match[2])
    else:
        fallback_title, fallback_season = clean_title(path.parent.name), 1

    match = EPISODE.search(stem)
    if match:
        season, episode = (int(match[1]), int(match[2])) if match[1] else (int(match[3]), int(match[4]))
        title = clean_title(stem[:match.start()]) or fallback_title
        return title or "Untitled", max(1, season), episode
    match = EP_ONLY.search(stem)
    if match:
        title = clean_title(stem[:match.start()]) or fallback_title
        return title or "Untitled", fallback_season, int(match[1])
    if folder:
        match = re.match(r"^(\d{1,3})(?:[ ._-]|$)", stem)
        return fallback_title or "Untitled", fallback_season, int(match[1]) if match else None
    title = clean_title(TECH_TAG.split(stem, 1)[0])
    return title or "Untitled", 1, None


def episode_number(name):
    match = EPISODE.search(name)
    if match:
        return int(match[2] or match[4])
    match = EP_ONLY.search(name)
    return int(match[1]) if match else None


def read_records(data):
    return [json.loads(p.read_text(encoding="utf-8")) for p in (data / "shows").glob("*.json")]


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temp = Path(stream.name)
            json.dump(value, stream, ensure_ascii=False)
        os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


class FolderScanner:
    def __init__(self, data, lock):
        self.data = Path(data).resolve()
        self.lock = lock
        self.sessions = {}

    def link_location(self, ident):
        if not re.fullmatch(r"[a-f0-9-]{36}", ident):
            raise ValueError("Invalid link identifier")
        return self.data / "links" / (ident + ".json")

    def link_metadata(self, ident):
        try:
            return json.loads(self.link_location(ident).read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return None

    def resolve_link(self, ident):
        item = self.link_metadata(ident)
        if not item:
            return None
        try:
            original = Path(item["path"])
            resolved = original.resolve(strict=True)
            if path_key(resolved) != path_key(original) or not resolved.is_file() or resolved.suffix.lower() not in VIDEO_TYPES:
                return None
            if within(resolved, self.data):
                return None
            return resolved, VIDEO_TYPES[resolved.suffix.lower()]
        except (OSError, RuntimeError, KeyError, TypeError, ValueError):
            return None

    def discover(self, folder):
        if not isinstance(folder, str) or not folder.strip():
            raise ValueError("Enter an absolute folder path.")
        raw = Path(folder.strip().strip('"')).expanduser()
        if not raw.is_absolute():
            raise ValueError("Use the full folder path, not a relative path.")
        root = raw.resolve(strict=True)
        if not root.is_dir() or within(root, self.data):
            raise ValueError("Select a folder outside NightStream's internal storage.")
        found, seen, entries, truncated, skipped = [], set(), 0, False, 0
        def unreadable(_error):
            nonlocal skipped
            skipped += 1
        for current, dirs, files in os.walk(root, followlinks=False, onerror=unreadable):
            current = Path(current)
            depth = len(current.relative_to(root).parts)
            dirs[:] = sorted((d for d in dirs if not d.startswith(".") and not is_redirect(current / d)
                              and not within(current / d, self.data)), key=natural)
            if depth >= MAX_DEPTH:
                truncated = truncated or bool(dirs)
                dirs.clear()
            entries += len(dirs) + len(files)
            for filename in sorted(files, key=natural):
                if len(found) >= MAX_FILES or entries > MAX_ENTRIES:
                    truncated = True
                    break
                candidate = current / filename
                if filename.startswith(".") or candidate.suffix.lower() not in VIDEO_TYPES or is_redirect(candidate):
                    continue
                try:
                    resolved = candidate.resolve(strict=True)
                    if not within(resolved, root) or within(resolved, self.data) or not resolved.is_file():
                        continue
                    key = path_key(resolved)
                    if key in seen:
                        continue
                    seen.add(key)
                    title, season, episode = identify(candidate)
                    found.append({"path": str(resolved), "name": candidate.name, "title": title,
                                  "season": season, "episode": episode})
                except (OSError, RuntimeError):
                    skipped += 1
            if len(found) >= MAX_FILES or entries > MAX_ENTRIES:
                truncated = True
                break
        return root, found, truncated, skipped

    def plan(self, candidates, records):
        grouped = defaultdict(list)
        series_titles = {}
        linked = set()
        for show in records:
            key = series_key(show["title"])
            series_titles.setdefault(key, show["title"])
            grouped[(key, int(show["season"]))].append(show)
            for ep in show.get("episodes", []):
                metadata = self.link_metadata(ep["id"])
                if metadata:
                    linked.add(path_key(metadata["path"]))
        plans, duplicates, conflicts = {}, 0, 0
        for item in sorted(candidates, key=lambda x: (series_key(x["title"]), x["season"], x["episode"] is None,
                                                       x["episode"] or 0, natural(name_key(x["name"])), name_key(x["name"]) != x["name"].casefold(), natural(x["name"]), x["path"])):
            key = (series_key(item["title"]), item["season"])
            matches = grouped[key]
            if len(matches) > 1:
                conflicts += 1
                continue
            if path_key(item["path"]) in linked:
                duplicates += 1
                continue
            if key not in plans:
                old = matches[0] if matches else None
                existing = old.get("episodes", []) if old else []
                plans[key] = {
                    "old": old, "title": old["title"] if old else series_titles.get(key[0], item["title"]),
                    "season": item["season"], "items": [],
                    "names": {name_key(ep["name"]) for ep in existing},
                    "numbers": {n for ep in existing if (n := ep.get("episodeNumber", episode_number(ep["name"]))) is not None},
                }
            plan = plans[key]
            # Numbered duplicate detection is scoped to the same series and season.
            number = item["episode"]
            if name_key(item["name"]) in plan["names"] or (number is not None and number in plan["numbers"]):
                duplicates += 1
                continue
            plan["items"].append(item)
            plan["names"].add(name_key(item["name"]))
            if number is not None:
                plan["numbers"].add(number)
            linked.add(path_key(item["path"]))
        return [p for p in plans.values() if p["items"]], duplicates, conflicts

    def scan(self, folder):
        root, candidates, truncated, skipped = self.discover(folder)
        with self.lock:
            now = time.monotonic()
            self.sessions = {k: v for k, v in self.sessions.items() if now - v["at"] < SCAN_TTL}
            while len(self.sessions) >= 6:
                self.sessions.pop(next(iter(self.sessions)))
            token = uuid.uuid4().hex
            self.sessions[token] = {"root": root, "items": candidates, "at": now}
            plans, duplicates, conflicts = self.plan(candidates, read_records(self.data))
        return {"token": token, "found": len(candidates), "ready": sum(len(p["items"]) for p in plans),
                "duplicates": duplicates, "conflicts": conflicts, "truncated": truncated, "skipped": skipped,
                "groups": [{"title": p["title"], "season": p["season"], "count": len(p["items"]),
                            "existing": bool(p["old"]), "sample": [x["name"] for x in p["items"][:3]]} for p in plans]}

    def commit(self, token):
        if not isinstance(token, str):
            raise ValueError("Scan the folder again before importing.")
        with self.lock:
            session = self.sessions.pop(token, None)
            if not session or time.monotonic() - session["at"] >= SCAN_TTL:
                raise ValueError("Scan expired. Scan the folder again.")
            valid, missing = [], 0
            for item in session["items"]:
                try:
                    original = Path(item["path"])
                    resolved = original.resolve(strict=True)
                    if (path_key(resolved) != path_key(original) or not within(resolved, session["root"])
                            or within(resolved, self.data) or not resolved.is_file() or resolved.suffix.lower() not in VIDEO_TYPES):
                        raise ValueError("File changed")
                    valid.append(item)
                except (OSError, RuntimeError, ValueError):
                    missing += 1
            plans, duplicates, conflicts = self.plan(valid, read_records(self.data))
            imported, groups, errors = 0, 0, []
            for plan in plans:
                old = plan["old"]
                show = dict(old) if old else {"id": str(uuid.uuid4()), "title": plan["title"], "season": plan["season"],
                                            "created": int(time.time() * 1000), "episodes": []}
                show["episodes"] = list(show["episodes"])
                links = []
                try:
                    for item in plan["items"]:
                        ident = str(uuid.uuid4())
                        link = self.link_location(ident)
                        atomic_json(link, {"path": item["path"]})
                        links.append(link)
                        ep = {"id": ident, "name": item["name"], "position": 0, "duration": 0, "linked": True}
                        if item["episode"] is not None:
                            ep["episodeNumber"] = item["episode"]
                        show["episodes"].append(ep)
                    atomic_json(self.data / "shows" / (show["id"] + ".json"), show)
                except (OSError, ValueError):
                    for link in links:
                        try:
                            link.unlink(missing_ok=True)
                        except OSError:
                            pass
                    errors.append(plan["title"] + " · Season " + str(plan["season"]))
                    continue
                imported += len(plan["items"])
                groups += 1
            return {"imported": imported, "groups": groups, "duplicates": duplicates, "conflicts": conflicts,
                    "missing": missing, "errors": errors}
