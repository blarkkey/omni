#!/usr/bin/env python3
"""Service social OMNI.

Ce petit service central (bibliothèque standard uniquement) fournit à OMNI :

- le nombre total d'utilisateurs et le nombre de personnes en ligne ;
- les demandes d'ami et la liste d'amis, indexées sur l'identité Discord ;
- la présence : jeu lancé et musique écoutée, visible par les amis uniquement.

L'identité est toujours vérifiée auprès de Discord : le client transmet son
jeton OAuth Discord, le service appelle ``/users/@me`` puis émet son propre
jeton opaque. Aucun mot de passe ne transite.

Lancement local :

    python server.py --port 7440

Variables d'environnement :

    OMNI_SOCIAL_DB        chemin de la base SQLite (défaut : social.db)
    OMNI_SOCIAL_HOST      adresse d'écoute (défaut : 0.0.0.0)
    OMNI_SOCIAL_PORT      port d'écoute (défaut : 7440)
    OMNI_SOCIAL_PROXY=1   lire X-Forwarded-For derrière un reverse proxy
    OMNI_SOCIAL_TRUSTED   liste d'identifiants Discord autorisés (test)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import secrets
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "1.0.0"
DISCORD_API = "https://discord.com/api/v10"
USER_AGENT = f"OMNI-Social/{VERSION}"

ONLINE_WINDOW = 120          # secondes sans heartbeat avant "hors ligne"
TOKEN_TTL = 180 * 24 * 3600  # durée de vie du jeton OMNI
BODY_LIMIT = 64 * 1024
MAX_FRIENDS = 500
MAX_FRIEND_REQUESTS_PER_HOUR = 40

log = logging.getLogger("omni-social")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            TEXT PRIMARY KEY,
    username      TEXT NOT NULL,
    username_key  TEXT NOT NULL,
    display_name  TEXT NOT NULL,
    avatar        TEXT NOT NULL DEFAULT '',
    created_at    INTEGER NOT NULL,
    last_seen     INTEGER NOT NULL DEFAULT 0,
    game_name     TEXT NOT NULL DEFAULT '',
    game_started  INTEGER NOT NULL DEFAULT 0,
    music_title   TEXT NOT NULL DEFAULT '',
    music_artist  TEXT NOT NULL DEFAULT '',
    music_source  TEXT NOT NULL DEFAULT '',
    presence_at   INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_users_key ON users(username_key);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

CREATE TABLE IF NOT EXISTS friendships (
    user_a       TEXT NOT NULL,
    user_b       TEXT NOT NULL,
    status       TEXT NOT NULL,
    requested_by TEXT NOT NULL,
    created_at   INTEGER NOT NULL,
    updated_at   INTEGER NOT NULL,
    PRIMARY KEY (user_a, user_b)
);
CREATE INDEX IF NOT EXISTS idx_friends_a ON friendships(user_a);
CREATE INDEX IF NOT EXISTS idx_friends_b ON friendships(user_b);
"""


# --------------------------------------------------------------------------- #
#  Base de données
# --------------------------------------------------------------------------- #

class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        self.lock = threading.Lock()
        self._init()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def _init(self) -> None:
        folder = Path(self.path).expanduser().resolve().parent
        folder.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(SCHEMA)
        log.info("Base sociale : %s", self.path)

    def user_by_token(self, token: str) -> sqlite3.Row | None:
        if not token:
            return None
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with self.connect() as connection:
            row = connection.execute(
                "SELECT users.* FROM sessions JOIN users ON users.id = sessions.user_id"
                " WHERE sessions.token_hash = ? AND sessions.expires_at >= ?",
                (token_hash, int(time.time())),
            ).fetchone()
        return row

    def user_by_id(self, user_id: str) -> sqlite3.Row | None:
        with self.connect() as connection:
            return connection.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()

    def upsert_user(self, profile: dict) -> tuple[sqlite3.Row, str]:
        """Crée le compte au premier passage et émet une session OMNI."""
        now = int(time.time())
        user_id = str(profile["id"])
        username = str(profile.get("username") or "utilisateur")[:64]
        display_name = str(profile.get("global_name") or username)[:64]
        avatar = str(profile.get("avatar_url") or "")[:300]
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        token_expires = now + TOKEN_TTL

        with self.connect() as connection:
            existing = connection.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            if existing is None:
                base_key = username.casefold()
                key = base_key
                suffix = 1
                while connection.execute(
                    "SELECT 1 FROM users WHERE username_key = ? AND id <> ?",
                    (key, user_id),
                ).fetchone():
                    # Discord garantit l'unicité des pseudos ; ce suffixe ne sert
                    # qu'aux très vieux comptes à discriminateur.
                    key = f"{base_key}#{user_id[-4:]}" if suffix == 1 else f"{base_key}#{suffix}"
                    suffix += 1
                connection.execute(
                    "INSERT INTO users (id, username, username_key, display_name, avatar,"
                    " created_at, last_seen)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (user_id, username, key, display_name, avatar, now, now),
                )
            else:
                connection.execute(
                    "UPDATE users SET username = ?, display_name = ?, avatar = ?, last_seen = ?"
                    " WHERE id = ?",
                    (username, display_name, avatar, now, user_id),
                )
            connection.execute(
                "DELETE FROM sessions WHERE expires_at < ?", (now,)
            )
            connection.execute(
                "INSERT OR REPLACE INTO sessions (token_hash, user_id, created_at, expires_at)"
                " VALUES (?, ?, ?, ?)",
                (token_hash, user_id, now, token_expires),
            )
            connection.commit()
            row = connection.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()
        return row, token

    def stats(self) -> dict:
        now = int(time.time())
        with self.connect() as connection:
            users = connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            online = connection.execute(
                "SELECT COUNT(*) FROM users WHERE last_seen >= ?", (now - ONLINE_WINDOW,)
            ).fetchone()[0]
        return {"users": int(users), "online": int(online), "window": ONLINE_WINDOW}

    def set_presence(self, user_id: str, game: dict | None, music: dict | None) -> None:
        now = int(time.time())
        game_name = str((game or {}).get("name") or "")[:80]
        try:
            game_started = int((game or {}).get("started") or 0)
        except (TypeError, ValueError):
            game_started = 0
        music_title = str((music or {}).get("title") or "")[:120]
        music_artist = str((music or {}).get("artist") or "")[:120]
        music_source = str((music or {}).get("source") or "")[:40]
        with self.connect() as connection:
            connection.execute(
                "UPDATE users SET last_seen = ?, presence_at = ?, game_name = ?,"
                " game_started = ?, music_title = ?, music_artist = ?, music_source = ?"
                " WHERE id = ?",
                (now, now, game_name, game_started, music_title, music_artist, music_source, user_id),
            )
            connection.commit()

    def users_by_ids(self, ids: list[str]) -> dict[str, sqlite3.Row]:
        if not ids:
            return {}
        placeholders = ",".join("?" for _ in ids)
        with self.connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM users WHERE id IN ({placeholders})", ids
            ).fetchall()
        return {str(row["id"]): row for row in rows}

    def friend_rows(self, user_id: str) -> list[sqlite3.Row]:
        with self.connect() as connection:
            return connection.execute(
                "SELECT * FROM friendships WHERE user_a = ? OR user_b = ?",
                (user_id, user_id),
            ).fetchall()

    def friend_request(self, user_id: str, target_id: str) -> str:
        """Retourne : sent | accepted | already | pending | self | full."""
        if user_id == target_id:
            return "self"
        a, b = sorted((user_id, target_id))
        now = int(time.time())
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM friendships WHERE user_a = ? AND user_b = ?", (a, b)
            ).fetchone()
            if row is not None:
                if row["status"] == "accepted":
                    return "already"
                if int(row["created_at"] or 0) and row["requested_by"] == user_id:
                    return "pending"
                # Demande croisée : on accepte directement.
                connection.execute(
                    "UPDATE friendships SET status = 'accepted', updated_at = ?"
                    " WHERE user_a = ? AND user_b = ?",
                    (now, a, b),
                )
                connection.commit()
                return "accepted"
            count = connection.execute(
                "SELECT COUNT(*) FROM friendships WHERE status = 'accepted'"
                " AND (user_a = ? OR user_b = ?)",
                (user_id, user_id),
            ).fetchone()[0]
            if int(count) >= MAX_FRIENDS:
                return "full"
            connection.execute(
                "INSERT INTO friendships (user_a, user_b, status, requested_by,"
                " created_at, updated_at) VALUES (?, ?, 'pending', ?, ?, ?)",
                (a, b, user_id, now, now),
            )
            connection.commit()
        return "sent"

    def respond(self, user_id: str, other_id: str, accept: bool) -> bool:
        a, b = sorted((user_id, other_id))
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM friendships WHERE user_a = ? AND user_b = ?", (a, b)
            ).fetchone()
            if row is None or row["status"] != "pending" or row["requested_by"] == user_id:
                return False
            if accept:
                connection.execute(
                    "UPDATE friendships SET status = 'accepted', updated_at = ?"
                    " WHERE user_a = ? AND user_b = ?",
                    (int(time.time()), a, b),
                )
            else:
                connection.execute(
                    "DELETE FROM friendships WHERE user_a = ? AND user_b = ?", (a, b)
                )
            connection.commit()
        return True

    def remove(self, user_id: str, other_id: str) -> bool:
        a, b = sorted((user_id, other_id))
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM friendships WHERE user_a = ? AND user_b = ?", (a, b)
            )
            connection.commit()
            return cursor.rowcount > 0

    def delete_user(self, user_id: str) -> None:
        with self.connect() as connection:
            connection.execute(
                "DELETE FROM friendships WHERE user_a = ? OR user_b = ?", (user_id, user_id)
            )
            connection.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            connection.execute("DELETE FROM users WHERE id = ?", (user_id,))
            connection.commit()


# --------------------------------------------------------------------------- #
#  Vérification Discord
# --------------------------------------------------------------------------- #

class DiscordError(Exception):
    pass


def discord_profile(token: str) -> dict:
    if os.environ.get("OMNI_SOCIAL_DEV_FAKE") == "1":
        # Uniquement pour les tests locaux : le jeton devient un identifiant.
        log.warning("MODE TEST : identité Discord simulée pour %s", token[:8])
        safe = "".join(char for char in token if char.isalnum())[:16] or "test"
        return {
            "id": "9" * 15 + str(abs(hash(safe)) % 1000).zfill(3),
            "username": safe,
            "global_name": safe.capitalize(),
            "avatar_url": "",
        }
    request = urllib.request.Request(
        DISCORD_API + "/users/@me",
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            payload = json.loads(response.read(1_000_000).decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise DiscordError("Jeton Discord invalide ou expiré.") from exc
        raise DiscordError(f"Discord a répondu {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise DiscordError("Discord est injoignable pour le moment.") from exc
    if not isinstance(payload, dict) or not str(payload.get("id") or "").isdigit():
        raise DiscordError("Réponse Discord inattendue.")
    avatar_hash = str(payload.get("avatar") or "")
    avatar_url = ""
    if avatar_hash:
        suffix = "gif" if avatar_hash.startswith("a_") else "png"
        avatar_url = f"https://cdn.discordapp.com/avatars/{payload['id']}/{avatar_hash}.{suffix}?size=128"
    return {
        "id": str(payload["id"]),
        "username": str(payload.get("username") or "utilisateur"),
        "global_name": str(payload.get("global_name") or ""),
        "avatar_url": avatar_url,
    }


def user_public(row: sqlite3.Row, include_presence: bool) -> dict:
    now = int(time.time())
    online = int(row["last_seen"] or 0) >= now - ONLINE_WINDOW
    payload = {
        "id": str(row["id"]),
        "username": str(row["username"]),
        "displayName": str(row["display_name"] or row["username"]),
        "avatar": str(row["avatar"] or ""),
        "online": online,
        "lastSeen": int(row["last_seen"] or 0),
        "createdAt": int(row["created_at"] or 0),
    }
    if include_presence and online:
        payload["game"] = (
            {
                "name": str(row["game_name"]),
                "started": int(row["game_started"] or 0),
            }
            if row["game_name"]
            else None
        )
        payload["music"] = (
            {
                "title": str(row["music_title"]),
                "artist": str(row["music_artist"]),
                "source": str(row["music_source"]),
            }
            if row["music_title"]
            else None
        )
    else:
        payload["game"] = None
        payload["music"] = None
    return payload


# --------------------------------------------------------------------------- #
#  Limitation de débit
# --------------------------------------------------------------------------- #

class RateLimiter:
    def __init__(self, limit: int, window: int) -> None:
        self.limit = limit
        self.window = window
        self.hits: dict[str, list[float]] = {}
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.time()
        with self.lock:
            if len(self.hits) > 5000:
                cutoff = now - self.window
                self.hits = {
                    item: [stamp for stamp in stamps if stamp > cutoff]
                    for item, stamps in self.hits.items()
                    if any(stamp > cutoff for stamp in stamps)
                }
            stamps = [stamp for stamp in self.hits.get(key, []) if stamp > now - self.window]
            if len(stamps) >= self.limit:
                self.hits[key] = stamps
                return False
            stamps.append(now)
            self.hits[key] = stamps
            return True


AUTH_LIMIT = RateLimiter(12, 600)
REQUEST_LIMIT = RateLimiter(MAX_FRIEND_REQUESTS_PER_HOUR, 3600)
PRESENCE_LIMIT = RateLimiter(600, 3600)


# --------------------------------------------------------------------------- #
#  Serveur HTTP
# --------------------------------------------------------------------------- #

class SocialHandler(BaseHTTPRequestHandler):
    server_version = "OMNI-Social/" + VERSION
    sys_version = ""

    # -- utilitaires ------------------------------------------------------- #

    def log_message(self, fmt: str, *args) -> None:
        log.info("%s %s", self.client_ip(), fmt % args)

    def client_ip(self) -> str:
        if os.environ.get("OMNI_SOCIAL_PROXY") == "1":
            forwarded = self.headers.get("X-Forwarded-For", "")
            if forwarded:
                return forwarded.split(",")[0].strip()[:64]
        return str(self.client_address[0])

    def send_json(self, payload: dict, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def fail(self, message: str, status: int = HTTPStatus.BAD_REQUEST) -> None:
        self.send_json({"ok": False, "error": message}, status)

    def read_json(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            raise ValueError("Contenu invalide.")
        if length <= 0:
            return {}
        if length > BODY_LIMIT:
            raise ValueError("Contenu trop volumineux.")
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Contenu JSON invalide.") from exc
        if not isinstance(payload, dict):
            raise ValueError("Contenu JSON invalide.")
        return payload

    def bearer(self) -> str:
        header = self.headers.get("Authorization", "")
        if header.lower().startswith("bearer "):
            return header[7:].strip()
        return ""

    def current_user(self) -> sqlite3.Row | None:
        return self.server.db.user_by_token(self.bearer())  # type: ignore[attr-defined]

    # -- routes ------------------------------------------------------------ #

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = urllib.parse.parse_qs(parsed.query)
        try:
            if path in ("/", "/v1/health"):
                self.send_json(
                    {
                        "ok": True,
                        "name": "OMNI Social",
                        "version": VERSION,
                        "stats": self.server.db.stats(),  # type: ignore[attr-defined]
                    }
                )
                return
            if path == "/v1/stats":
                payload = self.server.db.stats()  # type: ignore[attr-defined]
                self.send_json({"ok": True, **payload})
                return
            if path == "/v1/me":
                user = self.current_user()
                if user is None:
                    self.fail("Session OMNI expirée.", HTTPStatus.UNAUTHORIZED)
                    return
                self.send_json({"ok": True, "user": user_public(user, True), "stats": self._stats_for(user)})
                return
            if path == "/v1/friends":
                user = self.current_user()
                if user is None:
                    self.fail("Session OMNI expirée.", HTTPStatus.UNAUTHORIZED)
                    return
                self.send_json({"ok": True, **self._friends_payload(user)})
                return
            self.fail("Route inconnue.", HTTPStatus.NOT_FOUND)
        except Exception:
            log.exception("Erreur GET %s", path)
            self.fail("Erreur interne du service social.", HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path.rstrip("/") or "/"
        try:
            if path == "/v1/auth/discord":
                self._auth_discord()
                return
            if path == "/v1/presence":
                if not PRESENCE_LIMIT.allow(self.client_ip()):
                    self.fail(
                        "Trop de mises à jour de présence. Réessaie dans quelques minutes.",
                        HTTPStatus.TOO_MANY_REQUESTS,
                    )
                    return
            elif not REQUEST_LIMIT.allow(self.client_ip()):
                self.fail("Trop de requêtes. Réessaie dans quelques minutes.", HTTPStatus.TOO_MANY_REQUESTS)
                return
            user = self.current_user()
            if user is None:
                self.fail("Session OMNI expirée. Reconnecte Discord.", HTTPStatus.UNAUTHORIZED)
                return
            if path == "/v1/presence":
                self._presence(user)
                return
            if path == "/v1/friends/request":
                self._friend_request(user)
                return
            if path == "/v1/friends/respond":
                self._friend_respond(user)
                return
            if path == "/v1/friends/remove":
                self._friend_remove(user)
                return
            if path == "/v1/account/delete":
                self.server.db.delete_user(str(user["id"]))  # type: ignore[attr-defined]
                self.send_json({"ok": True})
                return
            self.fail("Route inconnue.", HTTPStatus.NOT_FOUND)
        except ValueError as exc:
            self.fail(str(exc))
        except Exception:
            log.exception("Erreur POST %s", path)
            self.fail("Erreur interne du service social.", HTTPStatus.INTERNAL_SERVER_ERROR)

    # -- handlers ---------------------------------------------------------- #

    def _auth_discord(self) -> None:
        if not AUTH_LIMIT.allow(self.client_ip()):
            self.fail("Trop de tentatives. Réessaie dans quelques minutes.", HTTPStatus.TOO_MANY_REQUESTS)
            return
        body = self.read_json()
        token = str(body.get("token") or "").strip()
        if not token or len(token) > 400:
            self.fail("Jeton Discord manquant.")
            return
        try:
            profile = discord_profile(token)
        except DiscordError as exc:
            self.fail(str(exc), HTTPStatus.UNAUTHORIZED)
            return
        row, session = self.server.db.upsert_user(profile)  # type: ignore[attr-defined]
        self.send_json(
            {
                "ok": True,
                "token": session,
                "expiresAt": int(time.time()) + TOKEN_TTL,
                "user": user_public(row, True),
                "stats": self.server.db.stats(),  # type: ignore[attr-defined]
            }
        )

    def _presence(self, user: sqlite3.Row) -> None:
        body = self.read_json()
        game = body.get("game")
        music = body.get("music")
        if game is not None and not isinstance(game, dict):
            raise ValueError("Présence de jeu invalide.")
        if music is not None and not isinstance(music, dict):
            raise ValueError("Présence musicale invalide.")
        self.server.db.set_presence(str(user["id"]), game, music)  # type: ignore[attr-defined]
        fresh = self.server.db.user_by_id(str(user["id"]))  # type: ignore[attr-defined]
        self.send_json(
            {
                "ok": True,
                "user": user_public(fresh, True) if fresh else None,
                "stats": self._stats_for(user),
                **self._friends_payload(fresh or user),
            }
        )

    def _friend_request(self, user: sqlite3.Row) -> None:
        body = self.read_json()
        handle = str(body.get("username") or "").strip().lstrip("@")
        if not handle:
            raise ValueError("Indique un pseudo Discord.")
        lowered = handle.casefold()
        with self.server.db.connect() as connection:  # type: ignore[attr-defined]
            target = connection.execute(
                "SELECT * FROM users WHERE id = ? OR username_key = ?",
                (handle, lowered),
            ).fetchone()
        if target is None:
            self.fail("Aucun utilisateur OMNI ne correspond à ce pseudo.", HTTPStatus.NOT_FOUND)
            return
        result = self.server.db.friend_request(str(user["id"]), str(target["id"]))  # type: ignore[attr-defined]
        messages = {
            "self": "Tu ne peux pas t'ajouter toi-même.",
            "already": "Vous êtes déjà amis.",
            "pending": "Une demande est déjà en attente.",
            "full": "Ta liste d'amis est pleine.",
        }
        if result in messages:
            self.fail(messages[result])
            return
        self.send_json(
            {
                "ok": True,
                "result": result,
                "message": (
                    "Demande acceptée : vous êtes amis."
                    if result == "accepted"
                    else f"Demande envoyée à {target['display_name'] or target['username']}."
                ),
                **self._friends_payload(user),
            }
        )

    def _friend_respond(self, user: sqlite3.Row) -> None:
        body = self.read_json()
        other = str(body.get("id") or "")
        accept = bool(body.get("accept"))
        if not other:
            raise ValueError("Demande invalide.")
        if not self.server.db.respond(str(user["id"]), other, accept):  # type: ignore[attr-defined]
            self.fail("Cette demande n'existe plus.", HTTPStatus.NOT_FOUND)
            return
        self.send_json(
            {
                "ok": True,
                "message": "Demande acceptée." if accept else "Demande refusée.",
                **self._friends_payload(user),
            }
        )

    def _friend_remove(self, user: sqlite3.Row) -> None:
        body = self.read_json()
        other = str(body.get("id") or "")
        if not other:
            raise ValueError("Ami invalide.")
        if not self.server.db.remove(str(user["id"]), other):  # type: ignore[attr-defined]
            self.fail("Cet ami n'est plus dans ta liste.", HTTPStatus.NOT_FOUND)
            return
        self.send_json({"ok": True, "message": "Ami retiré.", **self._friends_payload(user)})

    # -- vues -------------------------------------------------------------- #

    def _stats_for(self, user: sqlite3.Row) -> dict:
        stats = self.server.db.stats()  # type: ignore[attr-defined]
        rows = self.server.db.friend_rows(str(user["id"]))  # type: ignore[attr-defined]
        stats["friends"] = sum(1 for row in rows if row["status"] == "accepted")
        stats["incoming"] = sum(
            1 for row in rows if row["status"] == "pending" and row["requested_by"] != str(user["id"])
        )
        return stats

    def _friends_payload(self, user: sqlite3.Row) -> dict:
        user_id = str(user["id"])
        rows = self.server.db.friend_rows(user_id)  # type: ignore[attr-defined]
        accepted_ids: list[str] = []
        incoming: list[dict] = []
        outgoing: list[dict] = []
        for row in rows:
            other_id = str(row["user_b"] if row["user_a"] == user_id else row["user_a"])
            if row["status"] == "accepted":
                accepted_ids.append(other_id)
            elif row["requested_by"] == user_id:
                outgoing.append({"id": other_id, "since": int(row["created_at"] or 0)})
            else:
                incoming.append({"id": other_id, "since": int(row["created_at"] or 0)})

        people = self.server.db.users_by_ids(accepted_ids + [item["id"] for item in incoming] + [item["id"] for item in outgoing])  # type: ignore[attr-defined]

        friends = []
        for other_id in accepted_ids:
            row = people.get(other_id)
            if row is not None:
                friends.append(user_public(row, True))
        friends.sort(key=lambda item: (not item["online"], -item["lastSeen"]))

        def brief(entry: dict) -> dict | None:
            row = people.get(entry["id"])
            if row is None:
                return None
            return {**user_public(row, False), "since": entry["since"]}

        return {
            "me": user_public(user, True),
            "friends": friends,
            "incoming": [item for item in (brief(entry) for entry in incoming) if item],
            "outgoing": [item for item in (brief(entry) for entry in outgoing) if item],
            "stats": self._stats_for(user),
            "serverTime": int(time.time()),
            "onlineWindow": ONLINE_WINDOW,
        }


class SocialServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], database: Database):
        super().__init__(address, SocialHandler)
        self.db = database


# --------------------------------------------------------------------------- #
#  Démarrage
# --------------------------------------------------------------------------- #

def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Service social OMNI")
    parser.add_argument(
        "--host", default=os.environ.get("OMNI_SOCIAL_HOST", "0.0.0.0"), help="adresse d'écoute"
    )
    parser.add_argument(
        "--port", type=int, default=int(os.environ.get("OMNI_SOCIAL_PORT", "7440")), help="port"
    )
    parser.add_argument(
        "--db",
        default=os.environ.get("OMNI_SOCIAL_DB", str(Path(__file__).resolve().parent / "social.db")),
        help="base SQLite",
    )
    parser.add_argument("--debug", action="store_true", help="journal détaillé")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s  %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )
    database = Database(args.db)
    server = SocialServer((args.host, args.port), database)
    log.info("Service social OMNI %s sur http://%s:%s", VERSION, args.host, args.port)
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        log.info("Arrêt demandé.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
