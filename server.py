"""maimai ban/pick overlay.  pip install flask && python server.py
Admin:        http://localhost:5001/
OBS browser:  http://localhost:5001/overlay   (1920x1080, transparent background)
Reads round packs from ./songs, falling back to ../songs.txt.
"""
import json
import os
import tempfile
import threading
import time
from pathlib import Path
from flask import Flask, jsonify, request, render_template
from flask import send_from_directory

app = Flask(__name__, template_folder="templates", static_folder="static")
ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT.parent
app.config["TEMPLATES_AUTO_RELOAD"] = True
N = 8  # 2 rows x 4 cols
JACKET = "/jackets/{id}.png"
lock = threading.RLock()
session_file = None


def new_round():
    return {"slots": [None] * N, "phase": "BAN", "finalized": False}


S = new_round()


def parse(line):
    p = line.strip().rsplit(" - ", 4)  # rsplit: titles may contain " - "
    if len(p) != 5:
        return None
    return {"name": p[0], "artist": p[1], "diff": p[2], "level": p[3], "id": p[4]}


assert parse("A - B - Art - Master - 13.7 - 123") == {
    "name": "A - B", "artist": "Art", "diff": "Master", "level": "13.7", "id": "123"}


def load_songs():
    songs, jackets = [], {}
    for folder, stage, prefix, count in (
        ("1.16", "Round of 16", "r16", 8), ("1.8", "Quarterfinal", "qf", 4),
        ("1.4", "Semifinal", "sf", 2), ("final", "Final", "final", 1),
        ("tranh-3.4", "Third place", "third", 1),
    ):
        for n in range(1, count + 1):
            directory = ROOT / "songs" / folder
            letter = chr(64 + n) if count > 1 else ""
            label = stage
            pack = prefix
            if letter:
                directory /= letter if folder == "1.4" else f"Pack {letter}"
                label += f" · Pack {letter}"
                pack += f"_{n}"
            for path in sorted(directory.glob("songs_*.txt")):
                for line in path.read_text(encoding="utf-8-sig").splitlines():
                    parts = line.strip().rsplit(" - ", 5)
                    if len(parts) != 6 or not parts[4].isdigit():
                        continue
                    name, artist, kind, level, index, _ = parts
                    sid = prefix + letter + index
                    image = directory / "jackets" / f"{index}.png"
                    jackets[f"{sid}.png"] = image
                    songs.append(dict(name=name, artist=artist, level=level, id=sid,
                                      diff="STD" if kind == "Standard" else kind.upper(),
                                      stage=stage, pack=pack, pack_label=label,
                                      artwork=str(image.stat().st_mtime_ns) if image.is_file() else ""))
    if songs:
        return songs, jackets
    try:
        with open(DATA_DIR / "songs.txt", encoding="utf-8-sig") as f:
            return [s for s in map(parse, f) if s], {}
    except FileNotFoundError:
        return [], {}


catalog, images = [], {}
checked = -1
revision = 0
ui_version = ""


def refresh():
    global catalog, images, checked, revision, ui_version
    with lock:
        if time.monotonic() - checked < 1:
            return
        checked = time.monotonic()
        try:
            files = [Path(__file__), *ROOT.glob("templates/*.html"),
                     *ROOT.glob("static/*.css"), *ROOT.glob("static/*.js")]
            ui_version = str(max(path.stat().st_mtime_ns for path in files))
            updated, paths = load_songs()
        except (OSError, UnicodeError):
            app.logger.exception("Cannot refresh song packs")
            return
        if updated != catalog:
            catalog, images = updated, paths
            revision = str(time.time_ns())
            by_id = {song["id"]: song for song in catalog}
            for slot in S["slots"]:
                if slot and slot["id"] in by_id:
                    slot.update(by_id[slot["id"]])


@app.after_request
def no_cache(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def load_players():
    path = DATA_DIR / "players.txt"
    if not path.exists():
        path = DATA_DIR / "names.txt"
    try:
        with open(path, encoding="utf-8-sig") as f:
            return [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        return []


def snap():
    return {**S, "revision": revision, "ui": ui_version}


@app.get("/state")
def state():
    refresh()
    return jsonify(snap())


@app.get("/songs")
def songs():
    refresh()
    return jsonify(catalog)


@app.get("/players")
def players():
    return jsonify(load_players())


@app.get("/jackets/<path:filename>")
def jackets(filename):
    refresh()
    image = images.get(filename)
    if image:
        return send_from_directory(image.parent, image.name)
    return send_from_directory(DATA_DIR / "jackets", filename)


@app.post("/api")
def api():
    with lock:
        return update()


def update():
    d = request.get_json(force=True)
    a, i = d.get("action"), d.get("slot")
    if a in ("song", "status", "remove") and not (isinstance(i, int) and 0 <= i < N):
        return "bad slot", 400
    if a == "song":
        refresh()
        k = d.get("song")
        if isinstance(k, int) and 0 <= k < len(catalog):
            song = catalog[k]
        else:
            song = next((s for s in catalog if s["id"] == k), None)
        if not song:
            return "bad song", 400
        S["slots"][i] = {**song, "status": ""}
    elif a == "status":
        if d.get("status") not in ("", "ban", "pick") or not S["slots"][i]:
            return "bad status", 400
        S["slots"][i]["status"] = d["status"]
    elif a == "remove":
        S["slots"][i] = None
    elif a == "phase":
        if d.get("phase") not in ("BAN", "PICK"):
            return "bad phase", 400
        S["phase"] = d["phase"]
    elif a == "finalize":
        S["finalized"] = True
    elif a == "reset":
        S.update(new_round())
    else:
        return "bad action", 400
    if session_file:
        tmp = session_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(S), encoding="utf-8")
        tmp.replace(session_file)
    return jsonify(snap())


@app.get("/")
def admin():
    return render_template("admin.html")


@app.get("/overlay")
def overlay():
    return render_template("overlay.html", jacket=JACKET)


@app.get("/phase")
def phase():
    return render_template("phase.html")


if __name__ == "__main__":
    # The reloader parent owns the session; a fresh launch starts a new ban/pick.
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        session = tempfile.TemporaryDirectory(prefix="song-choices-")
        os.environ["SONG_CHOICES_SESSION"] = session.name
    session_file = Path(os.environ["SONG_CHOICES_SESSION"]) / "state.json"
    if session_file.exists():
        S = json.loads(session_file.read_text(encoding="utf-8"))
        S["slots"] = S["slots"][:N]
    app.run(host="0.0.0.0", port=5001, use_reloader=True)
