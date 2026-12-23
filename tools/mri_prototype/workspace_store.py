"""Local Workbench workstation setup and study records."""

from contextlib import contextmanager
from hashlib import file_digest
import json
from pathlib import Path
import sqlite3
from uuid import uuid4


STORE_ERRORS = (OSError, ValueError, sqlite3.Error)
STUDY_KINDS = {"prediction": "Tissue result", "head": "Head model"}


def fingerprint(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def result_identity(model):
    files = [model.labels[0]]
    if model.regions_source is not None:
        files.extend(model.regions_source)
    if model.mesh_path is not None:
        files.extend((model.mesh_path, model.volume.path))
    return ":".join(fingerprint(path) for path in dict.fromkeys(files))


class WorkspaceStore:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = self.directory / "studies.sqlite3"
        with self.connection() as database:
            database.executescript("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS studies (
                    id TEXT PRIMARY KEY,
                    source TEXT NOT NULL, digest TEXT NOT NULL, active_result TEXT,
                    updated INTEGER NOT NULL DEFAULT (unixepoch()), UNIQUE(digest)
                );
                CREATE TABLE IF NOT EXISTS results (
                    id TEXT PRIMARY KEY, study TEXT NOT NULL REFERENCES studies(id),
                    kind TEXT NOT NULL CHECK (kind IN ('prediction','head')),
                    path TEXT NOT NULL, digest TEXT NOT NULL, assume_mm INTEGER NOT NULL,
                    active_view TEXT, UNIQUE(study, kind, path, digest)
                );
                CREATE TABLE IF NOT EXISTS views (
                    result TEXT NOT NULL REFERENCES results(id), name TEXT NOT NULL COLLATE NOCASE,
                    state TEXT NOT NULL, PRIMARY KEY(result, name)
                );
            """)

    @contextmanager
    def connection(self):
        database = sqlite3.connect(self.path)
        try:
            database.row_factory = sqlite3.Row
            database.execute("PRAGMA foreign_keys = ON")
            with database:
                yield database
        finally:
            database.close()

    def setup(self):
        with self.connection() as database:
            row = database.execute("SELECT value FROM settings WHERE key='workstation'").fetchone()
            return json.loads(row["value"]) if row else None

    def save_setup(self, settings):
        with self.connection() as database:
            if settings.get("experiment") in ("E3", "E4"):
                raise ValueError(f"{settings['experiment']} is Technical Team only; it cannot be saved for Physician workspace.")
            database.execute("INSERT OR REPLACE INTO settings VALUES ('workstation', ?)", (json.dumps(settings),))

    def studies(self):
        with self.connection() as database:
            rows = database.execute("""
                SELECT s.*, r.kind, r.active_view FROM studies s LEFT JOIN results r ON s.active_result=r.id
                ORDER BY s.updated DESC, s.id
            """)
            return [dict(row) for row in rows]

    def remember_source(self, source, digest):
        with self.connection() as database:
            database.execute("""
                INSERT INTO studies(id, source, digest) VALUES (?, ?, ?)
                ON CONFLICT(digest) DO UPDATE SET source=excluded.source, updated=unixepoch()
            """, (uuid4().hex, str(source), digest))
            return database.execute("SELECT id FROM studies WHERE digest=?",
                                    (digest,)).fetchone()["id"]

    def add_result(self, study, kind, path, digest, assume_mm=False):
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            self.require_study(database, study)
            database.execute("""
                INSERT INTO results(id, study, kind, path, digest, assume_mm) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(study, kind, path, digest) DO NOTHING
            """, (uuid4().hex, study, kind, str(path), digest, assume_mm))
            result = database.execute(
                "SELECT id FROM results WHERE study=? AND kind=? AND path=? AND digest=?",
                (study, kind, str(path), digest)).fetchone()["id"]
            database.execute("UPDATE studies SET active_result=?, updated=unixepoch() WHERE id=?", (result, study))
            return result

    @staticmethod
    def require_study(database, study):
        row = database.execute("SELECT * FROM studies WHERE id=?", (study,)).fetchone()
        if row is None:
            raise PermissionError("This study is unavailable.")
        return row

    @staticmethod
    def require_result(database, result):
        row = database.execute("""
            SELECT * FROM results WHERE id=?
        """, (result,)).fetchone()
        if row is None:
            raise PermissionError("This result is unavailable.")
        return row

    def study(self, study):
        with self.connection() as database:
            row = dict(self.require_study(database, study))
            results = database.execute("SELECT * FROM results WHERE study=? ORDER BY rowid DESC", (study,))
            return row, [dict(result) for result in results]

    def activate_result(self, study, result):
        with self.connection() as database:
            self.require_study(database, study)
            if self.require_result(database, result)["study"] != study:
                raise PermissionError("The selected result belongs to another study.")
            database.execute("UPDATE studies SET active_result=?, updated=unixepoch() WHERE id=?", (result, study))

    def views(self, result):
        with self.connection() as database:
            row = self.require_result(database, result)
            rows = database.execute("SELECT name, state FROM views WHERE result=? ORDER BY name", (result,))
            return row["active_view"], {entry["name"]: json.loads(entry["state"]) for entry in rows}

    def save_view(self, result, name, state, *, replace=False):
        name = name.strip()
        if not name or len(name) > 80:
            raise ValueError("Enter a view name of 1–80 characters.")
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            self.require_result(database, result)
            try:
                database.execute("""
                    INSERT INTO views VALUES (?, ?, ?) ON CONFLICT(result, name) DO UPDATE
                    SET state=excluded.state WHERE ?
                """, (result, name, json.dumps(state, allow_nan=False), replace))
                if not database.execute("SELECT changes()").fetchone()[0]:
                    raise ValueError("That view name already exists. Enter a different name.")
            except sqlite3.IntegrityError as error:
                raise ValueError("The view could not be saved.") from error
            database.execute("UPDATE results SET active_view=? WHERE id=?", (name, result))
        return name

    def activate_view(self, result, name):
        with self.connection() as database:
            self.require_result(database, result)
            if not database.execute("SELECT 1 FROM views WHERE result=? AND name=?", (result, name)).fetchone():
                raise ValueError("The saved view is unavailable.")
            database.execute("UPDATE results SET active_view=? WHERE id=?", (name, result))
