#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OMNI — un lanceur local pour tous les jeux et applications du PC.

Le serveur écoute uniquement sur 127.0.0.1 et l'interface s'ouvre dans une
fenêtre Chrome dédiée (mode --app). Aucune donnée ne quitte la machine.
"""

from __future__ import annotations

import argparse
import base64
import colorsys
import ctypes
import getpass
import hashlib
import html as html_module
import json
import logging
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
import xml.etree.ElementTree as ET
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from logging.handlers import RotatingFileHandler
from pathlib import Path

APP_NAME = "OMNI"
VERSION = "1.5.1"
IS_FROZEN = bool(getattr(sys, "frozen", False))
if IS_FROZEN:
    BASE_DIR = Path(sys.executable).resolve().parent
    RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", BASE_DIR))
else:
    BASE_DIR = Path(__file__).resolve().parent
    RESOURCE_DIR = BASE_DIR
UI_DIR = RESOURCE_DIR / "ui"
TOOLS_DIR = RESOURCE_DIR / "tools"
CACHE_DIR = BASE_DIR / "cache"
ICON_DIR = CACHE_DIR / "icons"
ART_DIR = CACHE_DIR / "art"
BACKGROUND_DIR = CACHE_DIR / "backgrounds"
PROFILE_DIR = CACHE_DIR / "chrome-profile"
WEB_PROFILE_DIR = CACHE_DIR / "web-profile"
LOG_DIR = BASE_DIR / "logs"
CONFIG_PATH = BASE_DIR / "config.json"
ACCOUNTS_PATH = CACHE_DIR / "accounts.dat"
SOCIAL_PATH = CACHE_DIR / "social.dat"
SOCIAL_MEDIA_PATH = CACHE_DIR / "media.json"
DISCORD_AVATAR_PATH = CACHE_DIR / "discord-avatar.png"
DISCORD_API = "https://discord.com/api/v10"
DISCORD_AUTHORIZE = "https://discord.com/oauth2/authorize"
DISCORD_TOKEN_URL = "https://discord.com/api/oauth2/token"
DISCORD_REVOKE_URL = "https://discord.com/api/oauth2/token/revoke"
DISCORD_AVATAR_VERSION_MAX = 2 * 1024 * 1024
# Application Discord publique intégrée à OMNI. Un Application ID n'est pas
# un secret : il peut être partagé par toutes les installations.
DISCORD_DEFAULT_CLIENT_ID = "1579609235203821620"
# Service social central (nombre d'utilisateurs, amis, présence). Laisser vide
# désactive les fonctions sociales. Peut être remplacé par la variable
# d'environnement OMNI_SOCIAL_URL ou par config.json → social.server_url.
SOCIAL_DEFAULT_URL = "https://omni-social.omni-social-worker.workers.dev"
SOCIAL_TIMEOUT = 10
SOCIAL_ONLINE_REFRESH = 25
DISCORD_PENDING: dict[str, dict] = {}
DISCORD_PENDING_LOCK = threading.Lock()
DISCORD_SYNC_LOCK = threading.RLock()
ACCOUNTS_LOCK = threading.RLock()
DEFAULT_PORT = 7420
IS_WINDOWS = os.name == "nt"
CREATE_NO_WINDOW = 0x08000000 if IS_WINDOWS else 0
TOKEN = secrets.token_urlsafe(32)
PORT = DEFAULT_PORT
SERVER: ThreadingHTTPServer | None = None
CHROME_PROC: subprocess.Popen | None = None
SHUTDOWN_EVENT = threading.Event()
WATCHDOG_ENABLED = True
LAST_PING = time.time()
PING_SEEN = False
STARTED_AT = time.time()
ICON_LOCK = threading.Lock()
CONFIG_LOCK = threading.RLock()
ART_MISSING: set[tuple[str, str]] = set()
ART_MISSING_LOCK = threading.Lock()

for folder in (CACHE_DIR, ICON_DIR, ART_DIR, BACKGROUND_DIR, PROFILE_DIR, WEB_PROFILE_DIR, LOG_DIR):
    folder.mkdir(parents=True, exist_ok=True)

log = logging.getLogger("omni")


# --------------------------------------------------------------------------- #
#  Utilitaires généraux
# --------------------------------------------------------------------------- #

def setup_logging(debug: bool = False) -> None:
    handlers: list[logging.Handler] = [
        RotatingFileHandler(
            LOG_DIR / "omni.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
    ]
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.DEBUG if debug else logging.INFO,
        format="%(asctime)s  %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
        handlers=handlers,
        force=True,
    )


def show_error(title: str, message: str) -> None:
    log.error("%s — %s", title, message)
    if not IS_WINDOWS or sys.stderr is not None:
        return
    try:
        ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)
    except Exception:
        pass


def clean_name(value: str) -> str:
    if not value:
        return ""
    value = value.replace("\ufffd", "")
    value = re.sub(r"[\u2122\u00ae\u00a9]", "", value)
    value = re.sub(r"[\x00-\x1f\x7f]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def app_color(name: str) -> str:
    known = {
        "Fortnite": "#7c5cff",
        "Rocket League": "#2f7bff",
        "Fall Guys": "#ff4fa3",
        "League of Legends": "#c9a45c",
        "VALORANT": "#ff4655",
        "Riot Client": "#ff4655",
        "Roblox": "#e2231a",
        "EA app": "#ff3b30",
        "Steam": "#66c0f4",
        "Epic Games": "#b9b6ff",
        "Spotify": "#1db954",
        "Apple Music": "#fa243c",
        "Google Chrome": "#4285f4",
    }
    if name in known:
        return known[name]
    hue = (sum(ord(c) * (i + 7) for i, c in enumerate(name)) % 360) / 360.0
    r, g, b = colorsys.hls_to_rgb(hue, 0.58, 0.68)
    return "#{:02x}{:02x}{:02x}".format(int(r * 255), int(g * 255), int(b * 255))


def source_color(source: str) -> str:
    return {
        "Steam": "#66c0f4",
        "Epic Games": "#b9b6ff",
        "Riot Games": "#ff4655",
        "Roblox": "#e2231a",
        "Ajouté": "#a78bfa",
        "Applications": "#94a3b8",
    }.get(source, "#94a3b8")


# --------------------------------------------------------------------------- #
#  Espace web / divertissement
# --------------------------------------------------------------------------- #

WEB_SERVICES = [
    {
        "id": "web_youtube",
        "name": "YouTube",
        "sub": "Vidéos, abonnements et playlists",
        "description": "Retrouve ton compte, tes abonnements et toutes tes vidéos.",
        "url": "https://www.youtube.com/",
        "color": "#ff0033",
        "glyph": "youtube",
        "kind": "service",
    },
    {
        "id": "web_crunchyroll",
        "name": "Crunchyroll",
        "sub": "Anime, simulcasts et VOSTFR",
        "description": "Ton catalogue d'anime avec ta session et tes préférences.",
        "url": "https://www.crunchyroll.com/fr/",
        "color": "#f47521",
        "glyph": "tv",
        "kind": "service",
    },
    {
        "id": "web_adn",
        "name": "ADN",
        "sub": "Animation Digital Network",
        "description": "Anime en VF et VOSTFR, directement avec ton compte ADN.",
        "url": "https://animationdigitalnetwork.com/",
        "color": "#8b5cf6",
        "glyph": "sparkles",
        "kind": "service",
    },
    {
        "id": "web_spotify",
        "name": "Spotify Web",
        "sub": "Musique et podcasts",
        "description": "Le player Spotify dans Chrome, avec ton compte et tes playlists.",
        "url": "https://open.spotify.com/",
        "color": "#1db954",
        "glyph": "music",
        "kind": "service",
    },
    {
        "id": "web_browser",
        "name": "Navigateur OMNI",
        "sub": "Adresse, onglets et sessions",
        "description": "Tous tes autres sites, dans un vrai navigateur Chrome connecté.",
        "url": "https://www.google.com/",
        "color": "#22d3ee",
        "glyph": "globe",
        "kind": "browser",
    },
]


def web_service_public(entry: dict) -> dict:
    return {
        "id": entry["id"],
        "name": entry["name"],
        "sub": entry.get("sub", ""),
        "description": entry.get("description", ""),
        "url": entry.get("url", ""),
        "color": entry.get("color", "#8b5cf6"),
        "glyph": entry.get("glyph", "globe"),
        "kind": entry.get("kind", "service"),
    }


def normalize_web_url(raw: str) -> str:
    value = str(raw or "").strip()
    if not value:
        raise LaunchError("Indique une adresse web.")
    if len(value) > 2048:
        raise LaunchError("Cette adresse est trop longue.")

    has_scheme = bool(re.match(r"^[a-z][a-z0-9+.-]*://", value, re.IGNORECASE))
    if not has_scheme:
        host_like = bool(re.match(r"^[\w.-]+\.[a-z]{2,}(?:[/:?#].*)?$", value, re.IGNORECASE))
        if host_like:
            value = "https://" + value
        else:
            value = "https://www.google.com/search?q=" + urllib.parse.quote_plus(value)

    parts = urllib.parse.urlsplit(value)
    if parts.scheme.lower() not in {"http", "https"}:
        raise LaunchError("Seules les adresses http et https sont acceptées.")
    if not parts.hostname:
        raise LaunchError("Cette adresse web est invalide.")
    if parts.username or parts.password:
        raise LaunchError("Les adresses contenant un mot de passe ne sont pas acceptées.")
    return urllib.parse.urlunsplit(parts)


def ps_quote(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def aspect_ratio(path: Path) -> str:
    return str(path).lower()


def read_registry(root: int, path: str, name: str) -> str | None:
    if not IS_WINDOWS:
        return None
    try:
        import winreg

        with winreg.OpenKey(root, path) as key:
            value, _ = winreg.QueryValueEx(key, name)
            if isinstance(value, str) and value.strip():
                return value
    except Exception:
        pass
    return None


def find_first_file(paths: list[Path]) -> Path | None:
    for path in paths:
        try:
            if path.is_file():
                return path
        except OSError:
            continue
    return None


def env_path(name: str, default: str = "") -> Path:
    return Path(os.environ.get(name, default))


# --------------------------------------------------------------------------- #
#  Configuration
# --------------------------------------------------------------------------- #

DEFAULT_THEME = {
    "active": "violet",
    "accent": "#8b5cf6",
    "accent2": "#22d3ee",
    "themes": [],
}

ACCENT_PRESETS = {
    "violet": ("#8b5cf6", "#22d3ee"),
    "azure": ("#38bdf8", "#818cf8"),
    "rose": ("#fb7185", "#a78bfa"),
    "lime": ("#a3e635", "#22d3ee"),
}

DEFAULT_BACKGROUND = {
    "mode": "none",
    "images": [],
    "motion": True,
    "dim": 52,
    "interval": 16,
}

DEFAULT_CONFIG = {
    "version": 1,
    "favorites": [],
    "hidden": [],
    "custom_apps": [],
    "last_launched": None,
    "accent": "violet",
    "theme": dict(DEFAULT_THEME, themes=[]),
    "background": dict(DEFAULT_BACKGROUND, images=[]),
    "discord": {"client_id": DISCORD_DEFAULT_CLIENT_ID},
    "social": {"server_url": "", "share_presence": True},
}

DISCORD_CLIENT_ID = re.compile(r"^\d{15,25}$")

HEX_COLOR = re.compile(r"^#[0-9a-f]{6}$")
BACKGROUND_NAME = re.compile(r"^[0-9a-f]{32}\.(?:jpg|jpeg|png|webp|gif|bmp)$")
BACKGROUND_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
MAX_THEMES = 20
MAX_BACKGROUNDS = 16


def _hex_color(value, fallback: str = "#8b5cf6") -> str:
    text = value.strip().lower() if isinstance(value, str) else ""
    return text if HEX_COLOR.fullmatch(text) else fallback


def _clamp_int(value, minimum: int, maximum: int, fallback: int) -> int:
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        return fallback
    return max(minimum, min(maximum, number))


def _string_list(value) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        if isinstance(item, str) and item and item not in result:
            result.append(item)
    return result


def sanitize_theme(raw, legacy_accent=None) -> dict:
    saved = []
    if isinstance(raw, dict) and isinstance(raw.get("themes"), list):
        for item in raw["themes"]:
            if not isinstance(item, dict):
                continue
            theme_id = item.get("id")
            name = clean_name(str(item.get("name") or ""))[:32]
            if not (
                isinstance(theme_id, str)
                and re.fullmatch(r"theme_[0-9a-f]{8,16}", theme_id)
                and name
            ):
                continue
            if any(entry["id"] == theme_id for entry in saved):
                continue
            saved.append(
                {
                    "id": theme_id,
                    "name": name,
                    "accent": _hex_color(item.get("accent"), "#8b5cf6"),
                    "accent2": _hex_color(item.get("accent2"), "#22d3ee"),
                }
            )
            if len(saved) >= MAX_THEMES:
                break

    active = raw.get("active") if isinstance(raw, dict) else None
    accent = _hex_color(raw.get("accent"), "#8b5cf6") if isinstance(raw, dict) else "#8b5cf6"
    accent2 = _hex_color(raw.get("accent2"), "#22d3ee") if isinstance(raw, dict) else "#22d3ee"

    if isinstance(active, str) and active in ACCENT_PRESETS:
        accent, accent2 = ACCENT_PRESETS[active]
    elif active != "custom":
        entry = next((item for item in saved if item["id"] == active), None)
        if entry:
            accent, accent2 = entry["accent"], entry["accent2"]
        elif isinstance(legacy_accent, str) and legacy_accent in ACCENT_PRESETS:
            active = legacy_accent
            accent, accent2 = ACCENT_PRESETS[legacy_accent]
        else:
            active = "violet"
            accent, accent2 = ACCENT_PRESETS["violet"]

    return {
        "active": active,
        "accent": accent,
        "accent2": accent2,
        "themes": saved,
    }


def sanitize_background(raw) -> dict:
    background = dict(DEFAULT_BACKGROUND, images=[])
    if not isinstance(raw, dict):
        return background

    images: list[str] = []
    for name in raw.get("images") or []:
        if (
            isinstance(name, str)
            and BACKGROUND_NAME.fullmatch(name)
            and name not in images
            and (BACKGROUND_DIR / name).is_file()
        ):
            images.append(name)
        if len(images) >= MAX_BACKGROUNDS:
            break

    mode = raw.get("mode")
    background["mode"] = mode if mode in {"none", "photo", "slideshow"} else "none"
    background["images"] = images
    if not images:
        background["mode"] = "none"
    elif background["mode"] == "slideshow" and len(images) < 2:
        background["mode"] = "photo"
    background["motion"] = bool(raw.get("motion", True))
    background["dim"] = _clamp_int(raw.get("dim"), 0, 90, 52)
    background["interval"] = _clamp_int(raw.get("interval"), 6, 60, 16)
    return background


def sanitize_config(raw) -> dict:
    config = dict(DEFAULT_CONFIG)
    if isinstance(raw, dict):
        config["favorites"] = _string_list(raw.get("favorites"))
        config["hidden"] = _string_list(raw.get("hidden"))
        last = raw.get("last_launched")
        config["last_launched"] = last if isinstance(last, str) and last else None
        custom = raw.get("custom_apps")
        cleaned = []
        if isinstance(custom, list):
            for item in custom:
                if not isinstance(item, dict):
                    continue
                app_id = item.get("id")
                name = item.get("name")
                path = item.get("path")
                category = item.get("category")
                args = item.get("args", "")
                if not (
                    isinstance(app_id, str)
                    and app_id.startswith("custom_")
                    and isinstance(name, str)
                    and isinstance(path, str)
                ):
                    continue
                cleaned.append(
                    {
                        "id": app_id,
                        "name": clean_name(name)[:70],
                        "path": path,
                        "args": args if isinstance(args, str) else "",
                        "category": "app" if category == "app" else "game",
                        "added": item.get("added") if isinstance(item.get("added"), int) else 0,
                    }
                )
        config["custom_apps"] = cleaned
        config["theme"] = sanitize_theme(raw.get("theme"), raw.get("accent"))
        config["background"] = sanitize_background(raw.get("background"))
        discord = raw.get("discord")
        client_id = DISCORD_DEFAULT_CLIENT_ID
        if isinstance(discord, dict):
            candidate = discord.get("client_id")
            if isinstance(candidate, str) and candidate.strip():
                if DISCORD_CLIENT_ID.fullmatch(candidate.strip()):
                    client_id = candidate.strip()
        config["discord"] = {"client_id": client_id}
        social = raw.get("social")
        server_url = ""
        share_presence = True
        if isinstance(social, dict):
            server_url = normalize_social_url(social.get("server_url"))
            share_presence = bool(social.get("share_presence", True))
        config["social"] = {"server_url": server_url, "share_presence": share_presence}
        active = config["theme"]["active"]
        config["accent"] = active if active in ACCENT_PRESETS else "violet"
    return config


def load_config() -> dict:
    with CONFIG_LOCK:
        if not CONFIG_PATH.exists():
            return sanitize_config({})
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
            return sanitize_config(raw)
        except Exception as exc:
            log.warning("config.json illisible (%s) — réinitialisation en douceur", exc)
            try:
                backup = CONFIG_PATH.with_name(f"config.illisible-{int(time.time())}.json")
                CONFIG_PATH.replace(backup)
            except Exception:
                pass
            return sanitize_config({})


def save_config(config: dict) -> None:
    with CONFIG_LOCK:
        tmp = CONFIG_PATH.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(sanitize_config(config), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(tmp, CONFIG_PATH)


# --------------------------------------------------------------------------- #
#  Comptes Discord
# --------------------------------------------------------------------------- #

class DiscordError(Exception):
    pass


class DiscordAuthError(DiscordError):
    pass


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.c_void_p)]


_CRYPT32 = None
_KERNEL32 = None


def _dpapi_libraries():
    global _CRYPT32, _KERNEL32
    if not IS_WINDOWS:
        raise OSError("DPAPI est disponible uniquement sous Windows.")
    if _CRYPT32 is None or _KERNEL32 is None:
        crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        crypt32.CryptProtectData.argtypes = [
            ctypes.POINTER(_DataBlob),
            ctypes.c_wchar_p,
            ctypes.POINTER(_DataBlob),
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.POINTER(_DataBlob),
        ]
        crypt32.CryptProtectData.restype = ctypes.c_int
        crypt32.CryptUnprotectData.argtypes = [
            ctypes.POINTER(_DataBlob),
            ctypes.POINTER(ctypes.c_wchar_p),
            ctypes.POINTER(_DataBlob),
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.POINTER(_DataBlob),
        ]
        crypt32.CryptUnprotectData.restype = ctypes.c_int
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        _CRYPT32, _KERNEL32 = crypt32, kernel32
    return _CRYPT32, _KERNEL32


def _dpapi_protect(data: bytes, description: str = "OMNI · comptes Discord") -> bytes:
    crypt32, kernel32 = _dpapi_libraries()
    buffer = ctypes.create_string_buffer(data, len(data))
    blob_in = _DataBlob(len(data), ctypes.cast(buffer, ctypes.c_void_p))
    blob_out = _DataBlob()
    if not crypt32.CryptProtectData(
        ctypes.byref(blob_in),
        description,
        None,
        None,
        None,
        0,
        ctypes.byref(blob_out),
    ):
        raise OSError(ctypes.get_last_error(), "CryptProtectData a échoué.")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _dpapi_unprotect(data: bytes) -> bytes:
    crypt32, kernel32 = _dpapi_libraries()
    buffer = ctypes.create_string_buffer(data, len(data))
    blob_in = _DataBlob(len(data), ctypes.cast(buffer, ctypes.c_void_p))
    blob_out = _DataBlob()
    if not crypt32.CryptUnprotectData(
        ctypes.byref(blob_in),
        None,
        None,
        None,
        None,
        0,
        ctypes.byref(blob_out),
    ):
        raise OSError(ctypes.get_last_error(), "CryptUnprotectData a échoué.")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _accounts_load() -> dict:
    with ACCOUNTS_LOCK:
        if not ACCOUNTS_PATH.is_file():
            return {}
        try:
            wrapper = json.loads(ACCOUNTS_PATH.read_text(encoding="utf-8"))
            if not isinstance(wrapper, dict):
                return {}
            payload = wrapper.get("payload")
            if not isinstance(payload, str):
                return {}
            raw = base64.b64decode(payload.encode("ascii"), validate=True)
            if wrapper.get("protected"):
                if not IS_WINDOWS:
                    return {}
                raw = _dpapi_unprotect(raw)
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception as exc:
            log.warning("accounts.dat illisible (%s) — reconnexion Discord nécessaire", exc)
            return {}


def _accounts_save(payload: dict) -> None:
    with ACCOUNTS_LOCK:
        ACCOUNTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        protected = bool(IS_WINDOWS)
        if protected:
            raw = _dpapi_protect(raw)
        wrapper = {
            "version": 1,
            "protected": protected,
            "payload": base64.b64encode(raw).decode("ascii"),
        }
        tmp = ACCOUNTS_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(wrapper), encoding="utf-8")
        os.replace(tmp, ACCOUNTS_PATH)


def _accounts_clear() -> None:
    with ACCOUNTS_LOCK:
        for path in (ACCOUNTS_PATH, DISCORD_AVATAR_PATH):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
    with DISCORD_PENDING_LOCK:
        DISCORD_PENDING.clear()


def discord_client_id() -> str:
    return (
        str(load_config().get("discord", {}).get("client_id") or "")
        or DISCORD_DEFAULT_CLIENT_ID
    )


def discord_redirect_uri() -> str:
    return f"http://127.0.0.1:{PORT}/oauth/discord"


def _discord_post_form(url: str, fields: dict, timeout: int = 20) -> dict:
    body = urllib.parse.urlencode(fields).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "User-Agent": f"OMNI/{VERSION} (local launcher)",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(2_000_000)
    except urllib.error.HTTPError as exc:
        log.warning("Discord a refusé une requête OAuth (HTTP %s)", exc.code)
        if url == DISCORD_TOKEN_URL and exc.code in (400, 401):
            if fields.get("grant_type") == "refresh_token":
                raise DiscordAuthError("Ta session Discord a expiré. Reconnecte-toi.") from exc
            raise DiscordAuthError(
                "Discord a refusé la connexion. Vérifie l'identifiant de l'application, "
                "l'URL de redirection et que « Public Client » est activé."
            ) from exc
        raise DiscordError("Discord a refusé la requête. Réessaie dans un instant.") from exc
    except Exception as exc:
        raise DiscordError("Discord est injoignable. Vérifie ta connexion internet.") from exc
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise DiscordError("Réponse Discord invalide.") from exc
    if not isinstance(data, dict):
        raise DiscordError("Réponse Discord invalide.")
    return data


def _discord_get(path: str, token: str, timeout: int = 20):
    request = urllib.request.Request(
        DISCORD_API + path,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
            "User-Agent": f"OMNI/{VERSION} (local launcher)",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(2_000_000)
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            raise DiscordAuthError("Ta session Discord a expiré. Reconnecte-toi.") from exc
        log.warning("Discord API %s a répondu HTTP %s", path, exc.code)
        raise DiscordError(
            "Discord n'a pas pu fournir tes comptes. Réessaie dans un instant."
        ) from exc
    except Exception as exc:
        raise DiscordError("Discord est injoignable. Vérifie ta connexion internet.") from exc
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise DiscordError("Réponse Discord invalide.") from exc


def _discord_token_exchange(code: str, verifier: str, redirect_uri: str, client_id: str) -> dict:
    data = _discord_post_form(
        DISCORD_TOKEN_URL,
        {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": client_id,
            "code_verifier": verifier,
        },
    )
    access_token = data.get("access_token")
    if not isinstance(access_token, str) or not access_token:
        raise DiscordAuthError("Discord n'a pas renvoyé de jeton d'accès.")
    return data


def _discord_refresh_token(payload: dict) -> dict:
    refresh_token = payload.get("refresh_token")
    client_id = str(payload.get("client_id") or discord_client_id())
    if not isinstance(refresh_token, str) or not refresh_token or not client_id:
        raise DiscordAuthError("Ta session Discord a expiré. Reconnecte-toi.")
    data = _discord_post_form(
        DISCORD_TOKEN_URL,
        {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": client_id,
        },
    )
    access_token = data.get("access_token")
    if not isinstance(access_token, str) or not access_token:
        raise DiscordAuthError("Ta session Discord a expiré. Reconnecte-toi.")
    return data


def _discord_ensure_token(payload: dict) -> dict:
    now = int(time.time())
    access_token = payload.get("access_token")
    expires_at = int(payload.get("expires_at") or 0)
    if isinstance(access_token, str) and access_token and expires_at > now + 90:
        return payload
    token = _discord_refresh_token(payload)
    payload["access_token"] = token["access_token"]
    if isinstance(token.get("refresh_token"), str) and token["refresh_token"]:
        payload["refresh_token"] = token["refresh_token"]
    payload["expires_at"] = now + int(token.get("expires_in") or 604800)
    payload["token_type"] = token.get("token_type") or "Bearer"
    payload["scope"] = token.get("scope") or payload.get("scope") or ""
    return payload


def _discord_sanitize_connections(raw) -> list[dict]:
    result: list[dict] = []
    seen: set[str] = set()
    if not isinstance(raw, list):
        return result
    for item in raw:
        if not isinstance(item, dict):
            continue
        connection_type = str(item.get("type") or "").strip().lower()
        if not connection_type or len(connection_type) > 32 or connection_type in seen:
            continue
        seen.add(connection_type)
        result.append(
            {
                "type": connection_type,
                "name": str(item.get("name") or "")[:80],
                "id": str(item.get("id") or "")[:80],
                "verified": bool(item.get("verified")),
            }
        )
    return result[:40]


def _discord_download_avatar(user: dict) -> None:
    user_id = str(user.get("id") or "")
    if not user_id:
        return
    avatar_hash = str(user.get("avatar") or "")
    if avatar_hash:
        url = (
            "https://cdn.discordapp.com/avatars/"
            + urllib.parse.quote(user_id)
            + "/"
            + urllib.parse.quote(avatar_hash)
            + ".png?size=160"
        )
    else:
        try:
            index = (int(user_id) >> 22) % 6
        except (TypeError, ValueError):
            index = 0
        url = f"https://cdn.discordapp.com/embed/avatars/{index}.png"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"OMNI/{VERSION} (local launcher)",
            "Accept": "image/*",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            content_type = (response.headers.get("Content-Type") or "").lower()
            if "image" not in content_type:
                return
            data = response.read(DISCORD_AVATAR_VERSION_MAX + 1)
        if not data or len(data) > DISCORD_AVATAR_VERSION_MAX:
            return
        tmp = DISCORD_AVATAR_PATH.with_suffix(".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, DISCORD_AVATAR_PATH)
    except Exception as exc:
        log.debug("Avatar Discord indisponible : %s", exc)


def discord_sync(payload: dict | None = None) -> dict:
    with DISCORD_SYNC_LOCK:
        if payload is None:
            payload = _accounts_load()
        if not isinstance(payload, dict) or not payload.get("access_token"):
            raise DiscordAuthError("Connecte d'abord ton compte Discord.")
        client_id = discord_client_id()
        if not client_id or payload.get("client_id") != client_id:
            raise DiscordAuthError("Cette connexion Discord n'est plus valide. Reconnecte-toi.")
        payload = _discord_ensure_token(payload)
        _accounts_save(payload)

        user = _discord_get("/users/@me", payload["access_token"])
        if not isinstance(user, dict) or not user.get("id"):
            raise DiscordError("Discord n'a pas renvoyé ton profil.")
        payload["user"] = {
            "id": str(user.get("id") or ""),
            "username": str(user.get("username") or "")[:80],
            "global_name": str(user.get("global_name") or "")[:80],
            "avatar": str(user.get("avatar") or "")[:120],
            "discriminator": str(user.get("discriminator") or "")[:8],
        }
        payload["warning"] = ""
        try:
            connections = _discord_get("/users/@me/connections", payload["access_token"])
            payload["connections"] = _discord_sanitize_connections(connections)
        except DiscordAuthError:
            raise
        except DiscordError as exc:
            log.warning("Comptes liés Discord indisponibles : %s", exc)
            payload["warning"] = (
                "Les comptes liés n'ont pas pu être récupérés. "
                "Clique sur Actualiser pour réessayer."
            )
            payload["connections"] = (
                payload.get("connections") if isinstance(payload.get("connections"), list) else []
            )
        payload["fetched_at"] = int(time.time())
        _accounts_save(payload)
        _discord_download_avatar(payload["user"])
        return payload


def discord_connect(code: str, verifier: str, redirect_uri: str, client_id: str) -> dict:
    with DISCORD_SYNC_LOCK:
        token = _discord_token_exchange(code, verifier, redirect_uri, client_id)
        payload = {
            "version": 1,
            "client_id": client_id,
            "access_token": token["access_token"],
            "refresh_token": token.get("refresh_token") or "",
            "token_type": token.get("token_type") or "Bearer",
            "scope": token.get("scope") or "",
            "expires_at": int(time.time()) + int(token.get("expires_in") or 604800),
            "fetched_at": 0,
            "user": {},
            "connections": [],
        }
        _accounts_save(payload)
        return discord_sync(payload)


def discord_logout() -> None:
    with DISCORD_SYNC_LOCK:
        payload = _accounts_load()
        token = payload.get("access_token") if isinstance(payload, dict) else None
        client_id = payload.get("client_id") if isinstance(payload, dict) else None
        if isinstance(token, str) and token:
            fields = {"token": token, "token_type_hint": "access_token"}
            if isinstance(client_id, str) and client_id:
                fields["client_id"] = client_id
            try:
                _discord_post_form(DISCORD_REVOKE_URL, fields, timeout=8)
            except Exception:
                pass
        _accounts_clear()


def accounts_public(config: dict | None = None) -> dict:
    config = config or load_config()
    client_id = str(config.get("discord", {}).get("client_id") or "")
    payload = _accounts_load()
    connected = bool(
        client_id
        and isinstance(payload, dict)
        and payload.get("client_id") == client_id
        and isinstance(payload.get("access_token"), str)
        and payload.get("access_token")
        and isinstance(payload.get("user"), dict)
        and payload["user"].get("id")
    )
    discord = {
        "configured": bool(client_id),
        "connected": connected,
        "clientId": client_id,
        "builtIn": client_id == DISCORD_DEFAULT_CLIENT_ID,
        "redirectUri": discord_redirect_uri(),
        "user": None,
        "connections": [],
        "fetchedAt": 0,
        "expiresAt": 0,
        "warning": "",
    }
    if connected:
        user = payload["user"]
        avatar_hash = str(user.get("avatar") or "")
        discord["user"] = {
            "id": str(user.get("id") or ""),
            "username": str(user.get("username") or ""),
            "displayName": str(user.get("global_name") or user.get("username") or "Discord"),
            "avatar": (
                "/api/discord/avatar?v=" + urllib.parse.quote(avatar_hash or "default")
                if DISCORD_AVATAR_PATH.is_file()
                else ""
            ),
        }
        discord["connections"] = _discord_sanitize_connections(payload.get("connections"))
        discord["fetchedAt"] = int(payload.get("fetched_at") or 0)
        discord["expiresAt"] = int(payload.get("expires_at") or 0)
        warning = payload.get("warning")
        if isinstance(warning, str):
            discord["warning"] = warning[:240]
    return {"discord": discord}


def discord_pending_create(client_id: str) -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest())
        .rstrip(b"=")
        .decode("ascii")
    )
    state = secrets.token_urlsafe(32)
    now = time.time()
    with DISCORD_PENDING_LOCK:
        for key, item in list(DISCORD_PENDING.items()):
            if now - float(item.get("created") or 0) > 900:
                DISCORD_PENDING.pop(key, None)
        while len(DISCORD_PENDING) >= 8:
            DISCORD_PENDING.pop(next(iter(DISCORD_PENDING)), None)
        DISCORD_PENDING[state] = {
            "verifier": verifier,
            "client_id": client_id,
            "redirect_uri": discord_redirect_uri(),
            "created": now,
        }
    return state, challenge


def discord_pending_take(state: str) -> dict | None:
    if not state:
        return None
    with DISCORD_PENDING_LOCK:
        entry = DISCORD_PENDING.pop(state, None)
    if not entry:
        return None
    if time.time() - float(entry.get("created") or 0) > 900:
        return None
    return entry


def discord_authorize_url(client_id: str, state: str, challenge: str) -> str:
    params = {
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": discord_redirect_uri(),
        "scope": "identify connections",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return DISCORD_AUTHORIZE + "?" + urllib.parse.urlencode(params)


# --------------------------------------------------------------------------- #
#  Service social OMNI (amis, présence, utilisateurs)
# --------------------------------------------------------------------------- #

class SocialError(Exception):
    def __init__(self, message: str, status: int = 0) -> None:
        super().__init__(message)
        self.status = status


class SocialAuthError(SocialError):
    pass


SOCIAL_LOCK = threading.RLock()
SOCIAL_SNAPSHOT_LOCK = threading.RLock()
SOCIAL_SESSION: dict = {}
SOCIAL_SNAPSHOT: dict = {
    "available": False,
    "connected": False,
    "serverUrl": "",
    "users": 0,
    "online": 0,
    "friends": [],
    "incoming": [],
    "outgoing": [],
    "me": None,
    "error": "",
    "updatedAt": 0,
    "sharePresence": True,
}
SOCIAL_WAKE = threading.Event()
SOCIAL_WORKER_STARTED = False
PRESENCE_LOCK = threading.RLock()
PRESENCE_GAME: dict | None = None
MEDIA_LOCK = threading.RLock()
MEDIA_STATE: dict = {"title": "", "artist": "", "source": "", "at": 0}


def normalize_social_url(value) -> str:
    """Valide et normalise l'adresse du service social."""
    text = value.strip() if isinstance(value, str) else ""
    if not text or len(text) > 200:
        return ""
    if any(char.isspace() for char in text):
        return ""
    try:
        parts = urllib.parse.urlsplit(text)
    except ValueError:
        return ""
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return ""
    if parts.username or parts.password:
        return ""
    try:
        port = parts.port
    except ValueError:
        return ""
    host = parts.hostname or ""
    if not host or "." not in host and host not in ("localhost", "127.0.0.1"):
        return ""
    if port is not None and not 1 <= port <= 65535:
        return ""
    netloc = parts.netloc.lower()
    return urllib.parse.urlunsplit((parts.scheme, netloc, parts.path.rstrip("/"), "", "")).rstrip("/")


def social_server_url(config: dict | None = None) -> str:
    override = normalize_social_url(os.environ.get("OMNI_SOCIAL_URL"))
    if override:
        return override
    config = config or load_config()
    configured = normalize_social_url(config.get("social", {}).get("server_url"))
    if configured:
        return configured
    return normalize_social_url(SOCIAL_DEFAULT_URL)


def _social_load() -> dict:
    with SOCIAL_LOCK:
        if not SOCIAL_PATH.is_file():
            return {}
        try:
            wrapper = json.loads(SOCIAL_PATH.read_text(encoding="utf-8"))
            if not isinstance(wrapper, dict) or not isinstance(wrapper.get("payload"), str):
                return {}
            raw = base64.b64decode(wrapper["payload"].encode("ascii"), validate=True)
            if wrapper.get("protected"):
                if not IS_WINDOWS:
                    return {}
                raw = _dpapi_unprotect(raw)
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception as exc:
            log.warning("social.dat illisible (%s) — reconnexion sociale nécessaire", exc)
            return {}


def _social_save(payload: dict) -> None:
    with SOCIAL_LOCK:
        SOCIAL_PATH.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        protected = bool(IS_WINDOWS)
        if protected:
            raw = _dpapi_protect(raw, "OMNI · session sociale")
        wrapper = {
            "version": 1,
            "protected": protected,
            "payload": base64.b64encode(raw).decode("ascii"),
        }
        tmp = SOCIAL_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(wrapper), encoding="utf-8")
        os.replace(tmp, SOCIAL_PATH)


def _social_clear() -> None:
    with SOCIAL_LOCK:
        try:
            SOCIAL_PATH.unlink(missing_ok=True)
        except OSError:
            pass


def social_reset_session(error: str = "") -> None:
    """Oublie la session sociale et vide les données visibles."""
    global SOCIAL_SESSION
    with SOCIAL_LOCK:
        SOCIAL_SESSION = {}
    _social_clear()
    with SOCIAL_SNAPSHOT_LOCK:
        SOCIAL_SNAPSHOT.update(
            {
                "connected": False,
                "friends": [],
                "incoming": [],
                "outgoing": [],
                "me": None,
                "error": error[:240],
            }
        )


def _social_request(
    method: str,
    path: str,
    body: dict | None = None,
    token: str = "",
    base: str = "",
    timeout: int = SOCIAL_TIMEOUT,
) -> dict:
    base = base or social_server_url()
    if not base:
        raise SocialError("Le service social OMNI n'est pas configuré.")
    data = None
    headers = {
        "Accept": "application/json",
        "User-Agent": f"OMNI/{VERSION} (Windows)",
    }
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(2_000_000)
    except urllib.error.HTTPError as exc:
        raw = exc.read(200_000)
        message = "Le service social a refusé la requête."
        try:
            payload = json.loads(raw.decode("utf-8"))
            if isinstance(payload, dict) and isinstance(payload.get("error"), str):
                message = payload["error"][:240]
        except Exception:
            pass
        if exc.code in (401, 403):
            raise SocialAuthError(message, exc.code) from exc
        if exc.code == 429:
            raise SocialError(message or "Trop de requêtes. Patiente un instant.", exc.code) from exc
        raise SocialError(message, exc.code) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SocialError("Service social injoignable. Vérifie ta connexion.") from exc
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SocialError("Réponse invalide du service social.") from exc
    if not isinstance(payload, dict):
        raise SocialError("Réponse invalide du service social.")
    if payload.get("ok") is False:
        message = payload.get("error")
        raise SocialError(str(message)[:240] if message else "Action refusée par le service social.")
    return payload


def _social_clean_user(raw, with_presence: bool = True, since: int | None = None) -> dict | None:
    if not isinstance(raw, dict):
        return None
    user_id = str(raw.get("id") or "")
    if not user_id.isdigit() or len(user_id) > 25:
        return None
    avatar = str(raw.get("avatar") or "")
    if not avatar.startswith("https://cdn.discordapp.com/"):
        avatar = ""
    user = {
        "id": user_id,
        "username": str(raw.get("username") or "utilisateur")[:64],
        "displayName": str(raw.get("displayName") or raw.get("username") or "Utilisateur")[:64],
        "avatar": avatar[:300],
        "online": bool(raw.get("online")),
        "lastSeen": int(raw.get("lastSeen") or 0),
        "createdAt": int(raw.get("createdAt") or 0),
    }
    if since is not None:
        user["since"] = int(since)
    if with_presence:
        game = raw.get("game")
        user["game"] = (
            {"name": str(game.get("name") or "")[:80], "started": int(game.get("started") or 0)}
            if isinstance(game, dict) and str(game.get("name") or "").strip()
            else None
        )
        music = raw.get("music")
        user["music"] = (
            {
                "title": str(music.get("title") or "")[:120],
                "artist": str(music.get("artist") or "")[:120],
                "source": str(music.get("source") or "")[:40],
            }
            if isinstance(music, dict) and str(music.get("title") or "").strip()
            else None
        )
    return user


def _social_apply(data: dict) -> None:
    if not isinstance(data, dict):
        return
    with SOCIAL_SNAPSHOT_LOCK:
        me = _social_clean_user(data.get("me"))
        if me:
            SOCIAL_SNAPSHOT["me"] = me
            SOCIAL_SNAPSHOT["connected"] = True
        for key in ("friends", "incoming", "outgoing"):
            entries = data.get(key)
            if not isinstance(entries, list):
                continue
            cleaned = []
            for entry in entries[:500]:
                if not isinstance(entry, dict):
                    continue
                since = 0
                if key != "friends":
                    try:
                        since = int(entry.get("since") or 0)
                    except (TypeError, ValueError):
                        since = 0
                user = _social_clean_user(entry, key == "friends", since if key != "friends" else None)
                if user:
                    cleaned.append(user)
            SOCIAL_SNAPSHOT[key] = cleaned
        stats = data.get("stats")
        if isinstance(stats, dict):
            try:
                SOCIAL_SNAPSHOT["users"] = max(0, int(stats.get("users") or 0))
                SOCIAL_SNAPSHOT["online"] = max(0, int(stats.get("online") or 0))
            except (TypeError, ValueError):
                pass
        SOCIAL_SNAPSHOT["updatedAt"] = int(time.time())
        SOCIAL_SNAPSHOT["error"] = ""


def social_public(config: dict | None = None, discord: dict | None = None) -> dict:
    config = config or load_config()
    url = social_server_url(config)
    if discord is None:
        discord = accounts_public(config)["discord"]
    with SOCIAL_SNAPSHOT_LOCK:
        snapshot = {
            "available": bool(url),
            "connected": bool(SOCIAL_SNAPSHOT.get("connected")),
            "serverUrl": url,
            "users": int(SOCIAL_SNAPSHOT.get("users") or 0),
            "online": int(SOCIAL_SNAPSHOT.get("online") or 0),
            "friends": list(SOCIAL_SNAPSHOT.get("friends") or []),
            "incoming": list(SOCIAL_SNAPSHOT.get("incoming") or []),
            "outgoing": list(SOCIAL_SNAPSHOT.get("outgoing") or []),
            "me": SOCIAL_SNAPSHOT.get("me"),
            "error": str(SOCIAL_SNAPSHOT.get("error") or "")[:240],
            "updatedAt": int(SOCIAL_SNAPSHOT.get("updatedAt") or 0),
        }
    snapshot["sharePresence"] = bool(config.get("social", {}).get("share_presence", True))
    if not url:
        snapshot["error"] = (
            "Le service social OMNI n'est pas configuré. "
            "Ajoute son adresse dans les paramètres pour activer les amis."
        )
    elif not discord.get("connected"):
        snapshot["error"] = "Connecte ton compte Discord pour retrouver tes amis."
    return snapshot


def social_register(base: str | None = None) -> dict:
    global SOCIAL_SESSION
    base = base or social_server_url()
    if not base:
        raise SocialError("Le service social OMNI n'est pas configuré.")
    config = load_config()
    payload = _accounts_load()
    client_id = str(config.get("discord", {}).get("client_id") or "")
    if (
        not isinstance(payload, dict)
        or payload.get("client_id") != client_id
        or not isinstance(payload.get("user"), dict)
        or not payload["user"].get("id")
    ):
        raise SocialAuthError("Connecte ton compte Discord pour créer ton profil OMNI.")
    if os.environ.get("OMNI_DEV_FAKE_DISCORD") == "1":
        log.warning("MODE TEST : jeton Discord simulé pour le service social")
    else:
        payload = discord_sync(payload)
    access_token = payload.get("access_token")
    if not isinstance(access_token, str) or not access_token:
        raise SocialAuthError("Ta session Discord a expiré. Reconnecte-toi.")
    data = _social_request("POST", "/v1/auth/discord", {"token": access_token}, base=base)
    session = {
        "version": 1,
        "server": base,
        "token": str(data.get("token") or ""),
        "userId": str((data.get("user") or {}).get("id") or ""),
        "expiresAt": int(data.get("expiresAt") or 0),
        "createdAt": int(time.time()),
    }
    if not session["token"]:
        raise SocialError("Le service social n'a pas créé de session.")
    with SOCIAL_LOCK:
        SOCIAL_SESSION = session
    _social_save(session)
    _social_apply(data)
    log.info("Profil social OMNI connecté (%s)", session["userId"])
    return session


def _social_session_valid(session: dict, base: str) -> bool:
    return bool(
        isinstance(session, dict)
        and session.get("token")
        and session.get("server") == base
        and int(session.get("expiresAt") or 0) > time.time() + 3600
    )


def _social_discord_ready(config: dict) -> bool:
    payload = _accounts_load()
    client_id = str(config.get("discord", {}).get("client_id") or "")
    return bool(
        client_id
        and isinstance(payload, dict)
        and payload.get("client_id") == client_id
        and isinstance(payload.get("access_token"), str)
        and payload.get("access_token")
        and isinstance(payload.get("user"), dict)
        and payload["user"].get("id")
    )


def _social_set_error(message: str, available: bool = True) -> None:
    with SOCIAL_SNAPSHOT_LOCK:
        SOCIAL_SNAPSHOT["available"] = available
        SOCIAL_SNAPSHOT["error"] = message[:240]


def social_worker_loop() -> None:
    global SOCIAL_SESSION
    with SOCIAL_LOCK:
        SOCIAL_SESSION = _social_load()
    next_heartbeat = 0.0
    next_public_stats = 0.0
    log.info("Service social : surveillance démarrée")
    while not SHUTDOWN_EVENT.is_set():
        try:
            config = load_config()
            base = social_server_url(config)
            if not base:
                with SOCIAL_SNAPSHOT_LOCK:
                    SOCIAL_SNAPSHOT["available"] = False
                    SOCIAL_SNAPSHOT["connected"] = False
                _social_set_error(
                    "Le service social OMNI n'est pas configuré. "
                    "Ajoute son adresse dans les paramètres.",
                    available=False,
                )
                SOCIAL_WAKE.wait(20)
                SOCIAL_WAKE.clear()
                continue
            if not _social_discord_ready(config):
                with SOCIAL_SNAPSHOT_LOCK:
                    SOCIAL_SNAPSHOT["available"] = True
                    SOCIAL_SNAPSHOT["connected"] = False
                _social_set_error("Connecte ton compte Discord pour retrouver tes amis.")
                if time.time() >= next_public_stats:
                    next_public_stats = time.time() + 30
                    try:
                        stats = _social_request("GET", "/v1/stats", base=base)
                        with SOCIAL_SNAPSHOT_LOCK:
                            SOCIAL_SNAPSHOT["users"] = max(0, int(stats.get("users") or 0))
                            SOCIAL_SNAPSHOT["online"] = max(0, int(stats.get("online") or 0))
                    except SocialError:
                        pass
                SOCIAL_WAKE.wait(6)
                SOCIAL_WAKE.clear()
                continue

            session = SOCIAL_SESSION
            if not _social_session_valid(session, base):
                try:
                    session = social_register(base)
                except SocialAuthError as exc:
                    with SOCIAL_SNAPSHOT_LOCK:
                        SOCIAL_SNAPSHOT["connected"] = False
                    _social_set_error(str(exc))
                    SOCIAL_WAKE.wait(12)
                    SOCIAL_WAKE.clear()
                    continue
                except SocialError as exc:
                    _social_set_error(str(exc))
                    SOCIAL_WAKE.wait(15)
                    SOCIAL_WAKE.clear()
                    continue

            now = time.time()
            if now >= next_heartbeat:
                body = {
                    "game": presence_game_payload(),
                    "music": presence_music_payload(config),
                }
                data = _social_request(
                    "POST",
                    "/v1/presence",
                    body,
                    token=str(session.get("token") or ""),
                    base=base,
                )
                _social_apply(data)
                next_heartbeat = time.time() + SOCIAL_ONLINE_REFRESH
            SOCIAL_WAKE.wait(max(1.0, next_heartbeat - time.time()))
            SOCIAL_WAKE.clear()
        except SocialAuthError:
            with SOCIAL_LOCK:
                SOCIAL_SESSION = {}
            _social_clear()
            next_heartbeat = 0
            with SOCIAL_SNAPSHOT_LOCK:
                SOCIAL_SNAPSHOT["connected"] = False
            _social_set_error("Ta session sociale a expiré. Reconnecte ton compte Discord.")
            SOCIAL_WAKE.wait(5)
            SOCIAL_WAKE.clear()
        except SocialError as exc:
            _social_set_error(str(exc))
            SOCIAL_WAKE.wait(12)
            SOCIAL_WAKE.clear()
        except Exception:
            log.exception("Erreur du service social")
            SOCIAL_WAKE.wait(20)
            SOCIAL_WAKE.clear()


def start_social_worker() -> None:
    global SOCIAL_WORKER_STARTED
    with SOCIAL_SNAPSHOT_LOCK:
        if SOCIAL_WORKER_STARTED:
            return
        SOCIAL_WORKER_STARTED = True
    threading.Thread(target=social_worker_loop, name="omni-social", daemon=True).start()
    threading.Thread(target=media_worker_loop, name="omni-media", daemon=True).start()


# -- présence : jeu lancé ---------------------------------------------------- #

def running_process_paths() -> list[str]:
    """Chemins des processus en cours (minuscules), sans dépendance externe."""
    if not IS_WINDOWS:
        return []
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.QueryFullProcessImageNameW.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_wchar_p,
            ctypes.POINTER(ctypes.c_uint32),
        ]
        kernel32.QueryFullProcessImageNameW.restype = ctypes.c_int
        psapi.EnumProcesses.argtypes = [ctypes.POINTER(ctypes.c_uint32), ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32)]
        psapi.EnumProcesses.restype = ctypes.c_int

        size = 4096
        while size <= 65536:
            array = (ctypes.c_uint32 * size)()
            needed = ctypes.c_uint32()
            if not psapi.EnumProcesses(array, ctypes.sizeof(array), ctypes.byref(needed)):
                return []
            count = min(size, needed.value // ctypes.sizeof(ctypes.c_uint32))
            if needed.value < ctypes.sizeof(array):
                break
            size *= 2
        paths: list[str] = []
        for pid in array[:count]:
            if not pid:
                continue
            handle = kernel32.OpenProcess(0x1000, False, int(pid))
            if not handle:
                continue
            try:
                buffer = ctypes.create_unicode_buffer(1024)
                length = ctypes.c_uint32(len(buffer))
                if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(length)):
                    paths.append(buffer.value.lower())
            finally:
                kernel32.CloseHandle(handle)
        return paths
    except Exception as exc:
        log.debug("Processus illisibles : %s", exc)
        return []


def presence_note_launch(app: dict) -> None:
    global PRESENCE_GAME
    if app.get("category") != "game":
        return
    action = app.get("_launch") or {}
    matches: list[str] = []
    exe_path = ""
    if action.get("type") == "exe":
        exe_path = str(action.get("path") or "").lower()
        if exe_path:
            matches.append(exe_path)
    folder = str(app.get("_folder") or "").lower()
    if folder and not app.get("_custom"):
        matches.append(folder.rstrip("\\") + "\\")
    with PRESENCE_LOCK:
        PRESENCE_GAME = {
            "id": str(app.get("id") or ""),
            "name": str(app.get("name") or "Jeu")[:80],
            "started": int(time.time()),
            "launched": time.time(),
            "seen": 0.0,
            "matches": matches,
        }
    log.info("Présence : jeu détecté (%s)", app.get("name"))


def presence_clear_game() -> None:
    global PRESENCE_GAME
    with PRESENCE_LOCK:
        PRESENCE_GAME = None


def presence_current_game() -> dict | None:
    with PRESENCE_LOCK:
        game = dict(PRESENCE_GAME) if PRESENCE_GAME else None
    if not game:
        return None
    now = time.time()
    if now - float(game.get("launched") or now) > 8 * 3600:
        presence_clear_game()
        return None
    matches = game.get("matches") or []
    if matches:
        paths = running_process_paths()
        if paths:
            found = any(any(path.startswith(prefix) for prefix in matches) for path in paths)
            if found:
                with PRESENCE_LOCK:
                    if PRESENCE_GAME and PRESENCE_GAME.get("id") == game.get("id"):
                        PRESENCE_GAME["seen"] = now
                return {"name": game["name"], "started": int(game.get("started") or now)}
            last_seen = float(game.get("seen") or 0)
            grace = 600 if not last_seen else 180
            if now - float(game.get("launched") or now) > grace and now - last_seen > grace:
                presence_clear_game()
                return None
        # Processus illisibles : on garde le jeu quelques heures.
    return {"name": game["name"], "started": int(game.get("started") or now)}


def presence_game_payload() -> dict | None:
    game = presence_current_game()
    if not game:
        return None
    return {"name": str(game.get("name") or "")[:80], "started": int(game.get("started") or 0)}


# -- présence : musique ------------------------------------------------------ #

MEDIA_SOURCE_LABELS = {
    "spotify.exe": "Spotify",
    "deezer.exe": "Deezer",
    "musicbee.exe": "MusicBee",
    "vlc.exe": "VLC",
    "chrome.exe": "Chrome",
    "msedge.exe": "Edge",
    "firefox.exe": "Firefox",
    "opera.exe": "Opera",
    "brave.exe": "Brave",
    "tidal.exe": "Tidal",
    "applemusic.exe": "Apple Music",
}


def _media_file_mtime() -> float:
    try:
        return SOCIAL_MEDIA_PATH.stat().st_mtime
    except OSError:
        return 0.0


def media_worker_loop() -> None:
    script = TOOLS_DIR / "media.ps1"
    if not script.is_file():
        log.info("Détection musicale désactivée (media.ps1 absent)")
        return
    while not SHUTDOWN_EVENT.is_set():
        proc = None
        try:
            proc = subprocess.Popen(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(script),
                    "-Path",
                    str(SOCIAL_MEDIA_PATH),
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=CREATE_NO_WINDOW,
                close_fds=True,
            )
            started = time.time()
            while proc.poll() is None and not SHUTDOWN_EVENT.is_set():
                if SHUTDOWN_EVENT.wait(20):
                    break
                if time.time() - started > 90 and _media_file_mtime() < time.time() - 60:
                    proc.kill()
                    break
        except Exception as exc:
            log.debug("Lecteur média indisponible : %s", exc)
        finally:
            if proc is not None and proc.poll() is None:
                try:
                    proc.kill()
                except OSError:
                    pass
        SHUTDOWN_EVENT.wait(15)


def presence_music_payload(config: dict | None = None) -> dict | None:
    config = config or load_config()
    if not bool(config.get("social", {}).get("share_presence", True)):
        return None
    try:
        raw = json.loads(SOCIAL_MEDIA_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(raw, dict):
        return None
    try:
        at = float(raw.get("at") or 0)
    except (TypeError, ValueError):
        return None
    if time.time() - at > 45 or str(raw.get("status") or "") != "Playing":
        return None
    title = str(raw.get("title") or "").strip()[:120]
    if not title:
        return None
    source = str(raw.get("source") or "").strip().lower()
    label = MEDIA_SOURCE_LABELS.get(source, "")
    if not label and source.endswith(".exe"):
        label = source[:-4].capitalize()
    return {
        "title": title,
        "artist": str(raw.get("artist") or "").strip()[:120],
        "source": label[:40],
    }


def show_omni_window() -> None:
    if not IS_WINDOWS:
        return
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenEventW.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p]
        kernel32.OpenEventW.restype = ctypes.c_void_p
        kernel32.SetEvent.argtypes = [ctypes.c_void_p]
        kernel32.SetEvent.restype = ctypes.c_int
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.restype = ctypes.c_int
        handle = kernel32.OpenEventW(0x0002, False, "OMNI.Launcher.Show")
        if handle:
            kernel32.SetEvent(handle)
            kernel32.CloseHandle(handle)
    except Exception:
        pass


def discord_oauth_page(ok: bool, title: str, message: str) -> bytes:
    color = "#34d399" if ok else "#fb7185"
    glyph = "✓" if ok else "!"
    hint = (
        "OMNI est revenu au premier plan. Tu peux fermer cet onglet."
        if ok
        else "Ferme cet onglet et réessaie depuis OMNI."
    )
    page = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<title>{html_module.escape(title)} — OMNI</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; min-height: 100vh; display: grid; place-items: center;
    background: radial-gradient(900px 600px at 50% -10%, rgba(139,92,246,.18), transparent 65%), #06070b;
    color: #f4f5f9; font-family: "Segoe UI", system-ui, sans-serif; padding: 24px;
  }}
  .card {{
    width: min(520px, 100%); padding: 40px 38px; border-radius: 26px;
    border: 1px solid rgba(255,255,255,.1); text-align: center;
    background: linear-gradient(180deg, rgba(255,255,255,.05), rgba(255,255,255,.015));
    box-shadow: 0 30px 80px rgba(0,0,0,.5);
  }}
  .badge {{
    width: 58px; height: 58px; margin: 0 auto 22px; display: grid; place-items: center;
    border-radius: 50%; font-size: 27px; font-weight: 700; color: #06070b;
    background: {color}; box-shadow: 0 0 0 10px color-mix(in srgb, {color} 14%, transparent);
  }}
  .brand {{ font-size: 12px; letter-spacing: .22em; color: #8d95a7; font-weight: 600; }}
  h1 {{ margin: 12px 0 10px; font-size: 25px; letter-spacing: -.02em; }}
  p {{ margin: 0; color: #aab1c0; line-height: 1.6; font-size: 14px; }}
  .hint {{ margin-top: 24px; padding-top: 18px; border-top: 1px solid rgba(255,255,255,.08); font-size: 12px; color: #7b8394; }}
</style>
</head>
<body>
  <main class="card">
    <div class="badge">{glyph}</div>
    <div class="brand">OMNI · DISCORD</div>
    <h1>{html_module.escape(title)}</h1>
    <p>{html_module.escape(message)}</p>
    <p class="hint">{html_module.escape(hint)}</p>
  </main>
</body>
</html>"""
    return page.encode("utf-8")


# --------------------------------------------------------------------------- #
#  Lecture Valve KeyValues (libraryfolders.vdf / appmanifest_*.acf)
# --------------------------------------------------------------------------- #

def parse_vdf(text: str) -> dict:
    tokens: list[tuple[str, str | None]] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch in "{}":
            tokens.append((ch, None))
            i += 1
            continue
        if ch == '"':
            i += 1
            buf = []
            while i < n:
                if text[i] == "\\" and i + 1 < n:
                    buf.append(text[i + 1])
                    i += 2
                elif text[i] == '"':
                    i += 1
                    break
                else:
                    buf.append(text[i])
                    i += 1
            tokens.append(("str", "".join(buf)))
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        j = i
        while j < n and not text[j].isspace() and text[j] not in '{}"':
            j += 1
        tokens.append(("str", text[i:j]))
        i = j

    root: dict = {}
    stack: list[dict] = [root]
    current_key: str | None = None
    for kind, value in tokens:
        if kind == "{":
            child: dict = {}
            key = current_key if current_key is not None else str(len(stack[-1]))
            stack[-1][key] = child
            stack.append(child)
            current_key = None
        elif kind == "}":
            if len(stack) > 1:
                stack.pop()
            current_key = None
        else:
            if current_key is None:
                current_key = value if value is not None else ""
            else:
                stack[-1][current_key] = value if value is not None else ""
                current_key = None
    return root


# --------------------------------------------------------------------------- #
#  Détection des jeux
# --------------------------------------------------------------------------- #

STEAM_SKIP_IDS = {
    "228980",  # Steamworks Common Redistributables
    "1070560",  # Steam Linux Runtime 1.0
    "1391110",  # Steam Linux Runtime 2.0
    "1628350",  # Steam Linux Runtime 3.0
    "1493710",  # Proton Experimental
    "2348590",  # Proton Hotfix
}


def detect_steam() -> tuple[list[dict], Path | None]:
    if not IS_WINDOWS:
        return [], None
    try:
        import winreg
    except Exception:
        winreg = None

    steam_dir: Path | None = None
    candidates: list[str] = []
    if winreg:
        for root, key in (
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam"),
        ):
            value = read_registry(root, key, "SteamPath") or read_registry(root, key, "InstallPath")
            if value:
                candidates.append(value)
    candidates.extend(
        [
            r"C:\Program Files (x86)\Steam",
            r"C:\Program Files\Steam",
            str(env_path("LOCALAPPDATA") / "Steam"),
        ]
    )
    for candidate in candidates:
        path = Path(candidate.replace("/", "\\"))
        if (path / "steam.exe").is_file():
            steam_dir = path
            break
    if not steam_dir:
        return [], None

    steam_exe = steam_dir / "steam.exe"
    libraries: list[Path] = [steam_dir]
    library_file = steam_dir / "steamapps" / "libraryfolders.vdf"
    if library_file.is_file():
        try:
            data = parse_vdf(library_file.read_text(encoding="utf-8", errors="replace"))
            entries = data.get("libraryfolders", {})
            if isinstance(entries, dict):
                for value in entries.values():
                    if isinstance(value, dict):
                        lib_path = value.get("path")
                        if isinstance(lib_path, str) and lib_path:
                            libraries.append(Path(lib_path.replace("\\\\", "\\")))
        except Exception as exc:
            log.warning("Steam : libraryfolders.vdf illisible (%s)", exc)

    seen: set[str] = set()
    games: list[dict] = []
    for library in libraries:
        steamapps = library / "steamapps"
        if not steamapps.is_dir():
            continue
        try:
            manifests = list(steamapps.glob("appmanifest_*.acf"))
        except OSError:
            continue
        for manifest in manifests:
            try:
                data = parse_vdf(manifest.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                continue
            state = data.get("AppState") if isinstance(data.get("AppState"), dict) else data
            app_id = str(state.get("appid", "")).strip()
            name = clean_name(str(state.get("name", "")))
            install_dir = str(state.get("installdir", "")).strip()
            if not app_id.isdigit() or not name or not install_dir:
                continue
            if app_id in STEAM_SKIP_IDS or app_id in seen:
                continue
            lower_name = name.lower()
            if "redistributable" in lower_name or "steam linux runtime" in lower_name:
                continue
            folder = steamapps / "common" / install_dir
            if not folder.is_dir():
                continue
            try:
                size = int(state.get("SizeOnDisk", 0) or 0)
            except (TypeError, ValueError):
                size = 0
            seen.add(app_id)
            games.append(
                {
                    "id": f"steam_{app_id}",
                    "name": name,
                    "category": "game",
                    "source": "Steam",
                    "sub": "Steam",
                    "steam_id": int(app_id),
                    "size": size,
                    "color": app_color(name),
                    "_folder": str(folder),
                    "_launch": {"type": "steam", "value": app_id},
                    "_custom": False,
                    "added": 0,
                }
            )
    games.sort(key=lambda item: item["name"].casefold())
    log.info("Steam : %d jeu(x) détecté(s) dans %d bibliothèque(s)", len(games), len(libraries))
    return games, steam_exe


EPIC_FALLBACK_NAMES = {
    "fortnite": "Fortnite",
    "fn": "Fortnite",
    "sugar": "Rocket League",
    "rocketleague": "Rocket League",
}

EPIC_IGNORED_NAMES = ("contenu de", "content pack", "unreal engine")


def _epic_protocol_executable(command: str | None) -> Path | None:
    if not command:
        return None
    command = command.strip()
    if command.startswith('"'):
        end = command.find('"', 1)
        raw = command[1:end] if end > 1 else command.strip('"')
    else:
        raw = command.split(" ", 1)[0]
    raw = os.path.expandvars(raw.strip())
    if not raw:
        return None
    path = Path(raw)
    try:
        return path if path.is_file() else None
    except OSError:
        return None


def detect_epic_launcher() -> Path | None:
    launcher = find_first_file(
        [
            env_path("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))
            / "Epic Games"
            / "Launcher"
            / "EpicGamesLauncher.exe",
            Path(r"C:\Program Files (x86)\Epic Games\Launcher\Portal\Binaries\Win32\EpicGamesLauncher.exe"),
            Path(r"C:\Program Files\Epic Games\Launcher\Portal\Binaries\Win32\EpicGamesLauncher.exe"),
        ]
    )
    if launcher:
        return launcher
    if not IS_WINDOWS:
        return None
    import winreg

    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for key in (
            r"Software\Classes\com.epicgames.launcher\shell\open\command",
            r"Software\WOW6432Node\Classes\com.epicgames.launcher\shell\open\command",
        ):
            launcher = _epic_protocol_executable(read_registry(root, key, ""))
            if launcher:
                return launcher
    return None


def _epic_library_titles(egl_root: Path) -> dict[str, str]:
    titles: dict[str, str] = {}
    account_root = egl_root / "cache" / "prod" / "account"
    if not account_root.is_dir():
        return titles
    try:
        cache_files = sorted(account_root.glob("*/library-cache.json"))
    except OSError:
        cache_files = []
    for cache_file in cache_files:
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8-sig", errors="replace"))
        except Exception:
            continue
        items = data.get("items") if isinstance(data, dict) else None
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            relationship = str(item.get("relationshipId") or "").strip().casefold()
            title = clean_name(str(item.get("title") or ""))
            if relationship and title:
                titles.setdefault(relationship, title)
    return titles


def _epic_modern_installations(egl_root: Path) -> list[dict]:
    database = egl_root / "installations.jsonl"
    try:
        lines = database.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return []
    latest_complete: dict[str, dict] = {}
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except Exception:
            continue
        if not isinstance(entry, dict) or not entry.get("complete"):
            continue
        installation_id = str(entry.get("installationId") or "").strip().casefold()
        key = installation_id or "|".join(
            str(entry.get(field) or "").strip().casefold()
            for field in ("namespace", "itemId", "artifactId", "dir")
        )
        if key:
            latest_complete[key] = entry
    return list(latest_complete.values())


def _epic_fallback_name(artifact_id: str, folder: Path) -> str:
    artifact_key = artifact_id.strip().casefold()
    folder_key = folder.name.strip().casefold()
    if artifact_key in EPIC_FALLBACK_NAMES:
        return EPIC_FALLBACK_NAMES[artifact_key]
    if folder_key in EPIC_FALLBACK_NAMES:
        return EPIC_FALLBACK_NAMES[folder_key]
    if artifact_key and not re.fullmatch(r"[0-9a-f]{16,}", artifact_key):
        return clean_name(re.sub(r"[_-]+", " ", artifact_id))
    return clean_name(re.sub(r"[_-]+", " ", folder.name)) or "Jeu Epic Games"


def detect_epic() -> tuple[list[dict], Path | None]:
    launcher = detect_epic_launcher()
    games: list[dict] = []
    seen_folders: set[str] = set()
    seen_ids: set[str] = set()

    def add_game(
        name: str,
        folder: Path,
        executable: str,
        namespace: str,
        item_id: str,
        app_name: str,
    ) -> bool:
        name = clean_name(name)
        executable = executable.strip()
        namespace = namespace.strip()
        item_id = item_id.strip()
        app_name = app_name.strip()
        if not name or not executable or not namespace or not item_id or not app_name:
            return False
        lower = name.lower()
        if any(word in lower for word in EPIC_IGNORED_NAMES):
            return False
        try:
            if not folder.is_dir():
                return False
        except OSError:
            return False
        folder_key = os.path.normcase(os.path.normpath(str(folder)))
        if folder_key in seen_folders:
            return False
        slug_source = name if re.fullmatch(r"[0-9a-fA-F]{16,}", app_name) else app_name
        slug = re.sub(r"[^a-z0-9]+", "", slug_source.lower()) or f"item_{uuid.uuid4().hex[:8]}"
        app_id = "epic_" + slug
        if app_id in seen_ids:
            return False
        exe_path = folder / executable.replace("/", "\\")
        try:
            icon_source = exe_path if exe_path.is_file() else None
        except OSError:
            icon_source = None
        uri = (
            "com.epicgames.launcher://apps/"
            + urllib.parse.quote(f"{namespace}:{item_id}:{app_name}", safe="")
            + "?action=launch&silent=true"
        )
        seen_folders.add(folder_key)
        seen_ids.add(app_id)
        games.append(
            {
                "id": app_id,
                "name": name,
                "category": "game",
                "source": "Epic Games",
                "sub": "Epic Games",
                "steam_id": None,
                "size": 0,
                "color": app_color(name),
                "_folder": str(folder),
                "_icon_source": str(icon_source) if icon_source else None,
                "_launch": {"type": "uri", "value": uri},
                "_custom": False,
                "added": 0,
            }
        )
        return True

    modern_count = 0
    local_app_data = env_path("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))
    egl_root = local_app_data / "com.epicgames.eglv2"
    if egl_root.is_dir():
        titles = _epic_library_titles(egl_root)
        for entry in _epic_modern_installations(egl_root):
            dir_raw = str(entry.get("dir") or "").strip()
            namespace = str(entry.get("namespace") or "").strip()
            item_id = str(entry.get("itemId") or "").strip()
            app_name = str(entry.get("artifactId") or "").strip()
            executable = str(entry.get("launchExecutable") or "").strip()
            if not dir_raw or not app_name:
                continue
            folder = Path(dir_raw)
            relationship = f"{namespace}:{item_id}:{app_name}".casefold()
            name = titles.get(relationship) or _epic_fallback_name(app_name, folder)
            if add_game(name, folder, executable, namespace, item_id, app_name):
                modern_count += 1

    legacy_count = 0
    manifest_dir = env_path("PROGRAMDATA", r"C:\ProgramData") / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests"
    if manifest_dir.is_dir():
        for manifest in manifest_dir.glob("*.item"):
            try:
                data = json.loads(manifest.read_text(encoding="utf-8-sig", errors="replace"))
            except Exception:
                continue
            if not isinstance(data, dict) or not data.get("bIsApplication"):
                continue
            executable = str(data.get("LaunchExecutable") or "").strip()
            install_location = str(data.get("InstallLocation") or "").strip()
            name = str(data.get("DisplayName") or "")
            namespace = str(data.get("CatalogNamespace") or "").strip()
            item_id = str(data.get("CatalogItemId") or "").strip()
            app_name = str(data.get("AppName") or "").strip()
            if not install_location:
                continue
            if add_game(name, Path(install_location), executable, namespace, item_id, app_name):
                legacy_count += 1

    games.sort(key=lambda item: item["name"].casefold())
    log.info(
        "Epic : %d jeu(x) détecté(s) (nouveau lanceur : %d, manifestes classiques : %d)",
        len(games),
        modern_count,
        legacy_count,
    )
    return games, launcher


def detect_riot() -> tuple[list[dict], Path | None]:
    roots = [
        Path(r"C:\Riot Games"),
        env_path("ProgramFiles", r"C:\Program Files") / "Riot Games",
        env_path("ProgramFiles(x86)", r"C:\Program Files (x86)") / "Riot Games",
    ]
    root = next((item for item in roots if (item / "Riot Client" / "RiotClientServices.exe").is_file()), None)
    if not root:
        return [], None
    client = root / "Riot Client" / "RiotClientServices.exe"
    games: list[dict] = []

    league_client = root / "League of Legends" / "LeagueClient.exe"
    league_game = root / "League of Legends" / "Game" / "League of Legends.exe"
    if league_client.is_file():
        games.append(
            {
                "id": "riot_league_of_legends",
                "name": "League of Legends",
                "category": "game",
                "source": "Riot Games",
                "sub": "Riot Games",
                "steam_id": None,
                "size": 0,
                "color": app_color("League of Legends"),
                "_folder": str(league_client.parent),
                "_icon_source": str(league_game if league_game.is_file() else league_client),
                "_launch": {
                    "type": "exe",
                    "path": str(client),
                    "args": "--launch-product=league_of_legends --launch-patchline=live",
                },
                "_custom": False,
                "added": 0,
            }
        )

    valorant = root / "VALORANT" / "live" / "VALORANT.exe"
    if valorant.is_file():
        games.append(
            {
                "id": "riot_valorant",
                "name": "VALORANT",
                "category": "game",
                "source": "Riot Games",
                "sub": "Riot Games",
                "steam_id": None,
                "size": 0,
                "color": app_color("VALORANT"),
                "_folder": str(valorant.parent),
                "_icon_source": str(valorant),
                "_launch": {
                    "type": "exe",
                    "path": str(client),
                    "args": "--launch-product=valorant --launch-patchline=live",
                },
                "_custom": False,
                "added": 0,
            }
        )
    log.info("Riot Games : %d jeu(x) détecté(s)", len(games))
    return games, client


def detect_roblox() -> list[dict]:
    versions: list[Path] = []
    bases = [
        env_path("LOCALAPPDATA") / "Bloxstrap" / "Versions",
        env_path("LOCALAPPDATA") / "Roblox" / "Versions",
        env_path("ProgramFiles", r"C:\Program Files") / "Roblox" / "Versions",
        env_path("ProgramFiles(x86)", r"C:\Program Files (x86)") / "Roblox" / "Versions",
    ]
    for base in bases:
        if base.is_dir():
            try:
                versions.extend(base.glob("version-*/RobloxPlayerBeta.exe"))
            except OSError:
                pass
    versions = [item for item in versions if item.is_file()]
    if not versions:
        return []
    try:
        player = max(versions, key=lambda item: item.stat().st_mtime)
    except OSError:
        player = versions[0]
    log.info("Roblox détecté : %s", player)
    return [
        {
            "id": "roblox",
            "name": "Roblox",
            "category": "game",
            "source": "Roblox",
            "sub": "Roblox",
            "steam_id": None,
            "size": 0,
            "color": app_color("Roblox"),
            "_folder": str(player.parent),
            "_icon_source": str(player),
            "_launch": {"type": "exe", "path": str(player), "args": ""},
            "_custom": False,
            "added": 0,
        }
    ]


def detect_apple_music() -> dict | None:
    if not IS_WINDOWS:
        return None
    script = (
        "$ErrorActionPreference='SilentlyContinue';"
        "$p=Get-AppxPackage AppleInc.AppleMusicWin | Select-Object -First 1;"
        "if($p){[pscustomobject]@{pfn=$p.PackageFamilyName;location=$p.InstallLocation}"
        "|ConvertTo-Json -Compress}"
    )
    try:
        completed = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", script],
            capture_output=True,
            timeout=20,
            creationflags=CREATE_NO_WINDOW,
        )
        text = completed.stdout.decode("utf-8", errors="replace").strip()
        if not text:
            return None
        data = json.loads(text)
        pfn = str(data.get("pfn") or "")
        location = Path(str(data.get("location") or ""))
        if not pfn or not location.is_dir():
            return None
        app_id = "App"
        manifest = location / "AppxManifest.xml"
        if manifest.is_file():
            try:
                tree = ET.parse(manifest)
                for node in tree.getroot().iter():
                    if node.tag.endswith("Application"):
                        exe = (node.attrib.get("Executable") or "").lower()
                        if exe.endswith("applemusic.exe") or node.attrib.get("Id") == "App":
                            app_id = node.attrib.get("Id") or "App"
                            break
            except Exception:
                pass
        logo_candidates = [
            location / "Images" / "Square44x44Logo.targetsize-256.png",
            location / "Images" / "Square44x44Logo.scale-400.png",
            location / "Images" / "Square150x150Logo.scale-400.png",
            location / "Images" / "StoreLogo.png",
        ]
        logo = find_first_file(logo_candidates)
        return {
            "aumid": f"{pfn}!{app_id}",
            "location": str(location),
            "logo": str(logo) if logo else None,
        }
    except Exception as exc:
        log.info("Apple Music non détecté (%s)", exc)
        return None


def detect_chrome() -> Path | None:
    try:
        import winreg
    except Exception:
        winreg = None
    paths = [
        env_path("ProgramFiles", r"C:\Program Files") / "Google" / "Chrome" / "Application" / "chrome.exe",
        env_path("ProgramFiles(x86)", r"C:\Program Files (x86)") / "Google" / "Chrome" / "Application" / "chrome.exe",
        env_path("LOCALAPPDATA") / "Google" / "Chrome" / "Application" / "chrome.exe",
    ]
    which = shutil.which("chrome.exe")
    if which:
        paths.insert(0, Path(which))
    if winreg:
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            value = read_registry(root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe", "")
            if value:
                paths.insert(0, Path(value.strip('"')))
    return find_first_file(paths)


def detect_spotify() -> Path | None:
    return find_first_file(
        [
            env_path("APPDATA") / "Spotify" / "Spotify.exe",
            env_path("LOCALAPPDATA") / "Microsoft" / "WindowsApps" / "Spotify.exe",
            env_path("ProgramFiles", r"C:\Program Files") / "Spotify" / "Spotify.exe",
            env_path("ProgramFiles(x86)", r"C:\Program Files (x86)") / "Spotify" / "Spotify.exe",
        ]
    )


def detect_ea_app() -> Path | None:
    return find_first_file(
        [
            Path(r"C:\Program Files\Electronic Arts\EA Desktop\EA Desktop\EADesktop.exe"),
            Path(r"C:\Program Files (x86)\Electronic Arts\EA Desktop\EA Desktop\EADesktop.exe"),
        ]
    )


def build_apps(steam_exe: Path | None, epic_exe: Path | None, riot_client: Path | None) -> list[dict]:
    apps: list[dict] = []

    def add_app(
        app_id: str,
        name: str,
        sub: str,
        launch: dict,
        icon_source: Path | None,
        color: str,
    ) -> None:
        apps.append(
            {
                "id": app_id,
                "name": name,
                "category": "app",
                "source": "Applications",
                "sub": sub,
                "steam_id": None,
                "size": 0,
                "color": color,
                "_folder": str(icon_source.parent) if icon_source else None,
                "_icon_source": str(icon_source) if icon_source else None,
                "_launch": launch,
                "_custom": False,
                "added": 0,
            }
        )

    if steam_exe:
        add_app("app_steam", "Steam", "Launcher", {"type": "uri", "value": "steam://open/main"}, steam_exe, "#66c0f4")
    if epic_exe:
        add_app("app_epic_games", "Epic Games", "Launcher", {"type": "exe", "path": str(epic_exe), "args": ""}, epic_exe, "#b9b6ff")
    if riot_client:
        add_app("app_riot_client", "Riot Client", "Launcher", {"type": "exe", "path": str(riot_client), "args": ""}, riot_client, "#ff4655")
    ea_app = detect_ea_app()
    if ea_app:
        add_app("app_ea", "EA app", "Launcher", {"type": "exe", "path": str(ea_app), "args": ""}, ea_app, "#ff3b30")
    spotify = detect_spotify()
    if spotify:
        add_app("app_spotify", "Spotify", "Musique", {"type": "exe", "path": str(spotify), "args": ""}, spotify, "#1db954")
    apple = detect_apple_music()
    if apple:
        apps.append(
            {
                "id": "app_apple_music",
                "name": "Apple Music",
                "category": "app",
                "source": "Applications",
                "sub": "Musique",
                "steam_id": None,
                "size": 0,
                "color": app_color("Apple Music"),
                "_folder": apple["location"],
                "_icon_source": apple["logo"],
                "_icon_copy": True,
                "_launch": {"type": "aumid", "value": apple["aumid"]},
                "_custom": False,
                "added": 0,
            }
        )
    chrome = detect_chrome()
    if chrome:
        add_app("app_chrome", "Google Chrome", "Navigateur", {"type": "exe", "path": str(chrome), "args": ""}, chrome, "#4285f4")
    return apps
def custom_app_object(entry: dict) -> dict:
    path = Path(entry["path"])
    name = clean_name(entry["name"]) or path.stem
    category = "app" if entry.get("category") == "app" else "game"
    launch: dict = {"type": "exe", "path": str(path), "args": str(entry.get("args") or "")}
    return {
        "id": entry["id"],
        "name": name,
        "category": category,
        "source": "Ajouté",
        "sub": "Ajouté à la main",
        "steam_id": None,
        "size": 0,
        "color": app_color(name),
        "_folder": str(path.parent),
        "_icon_source": str(path) if path.is_file() else None,
        "_launch": launch,
        "_custom": True,
        "added": int(entry.get("added") or 0),
    }


def detect_all() -> list[dict]:
    started = time.time()
    steam_games, steam_exe = detect_steam()
    epic_games, epic_exe = detect_epic()
    riot_games, riot_client = detect_riot()
    roblox_games = detect_roblox()
    apps = build_apps(steam_exe, epic_exe, riot_client)
    games = steam_games + epic_games + riot_games + roblox_games
    games.sort(key=lambda item: item["name"].casefold())
    log.info(
        "Détection terminée en %.2fs : %d jeu(x), %d application(s)",
        time.time() - started,
        len(games),
        len(apps),
    )
    return games + apps


# --------------------------------------------------------------------------- #
#  Icônes et jaquettes
# --------------------------------------------------------------------------- #

def safe_icon_path(app_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", app_id)
    return ICON_DIR / f"{safe}.png"


def find_game_exe(folder: str | None) -> Path | None:
    if not folder:
        return None
    base = Path(folder)
    if not base.is_dir():
        return None
    skip = re.compile(
        r"(unins|redist|directx|vcredist|dotnet|crash|report|helper|setup|install|"
        r"launcher_backup|touchup|cleanup)",
        re.IGNORECASE,
    )
    preferred = re.compile(r"(shipping|win64|binaries|client)", re.IGNORECASE)
    deadline = time.time() + 2.5
    best: tuple[int, Path] | None = None
    scanned = 0
    for root, dirs, files in os.walk(base):
        if time.time() > deadline or scanned > 5000:
            break
        depth = len(Path(root).relative_to(base).parts)
        if depth >= 5:
            dirs[:] = []
        dirs[:] = [
            d
            for d in dirs
            if depth < 5
            and not d.startswith(".")
            and d.lower() not in {"redist", "redistributables", "directx", "support", "engine", "logs", "cache"}
        ]
        for filename in files:
            scanned += 1
            if not filename.lower().endswith(".exe") or skip.search(filename):
                continue
            candidate = Path(root) / filename
            try:
                size = candidate.stat().st_size
            except OSError:
                continue
            score = size + (5_000_000 if preferred.search(str(candidate)) else 0)
            if best is None or score > best[0]:
                best = (score, candidate)
        if scanned > 5000:
            break
    return best[1] if best else None


def run_icon_jobs(jobs: list[dict]) -> None:
    if not jobs:
        return
    script = TOOLS_DIR / "extract_icons.ps1"
    if not script.is_file():
        log.warning("Script extract_icons.ps1 introuvable")
        return
    jobs_path = CACHE_DIR / "icon_jobs.json"
    result_path = Path(str(jobs_path) + ".result.json")
    try:
        jobs_path.write_text(json.dumps(jobs, ensure_ascii=False), encoding="utf-8")
        if result_path.exists():
            result_path.unlink()
    except OSError as exc:
        log.warning("Impossible d'écrire la liste d'icônes : %s", exc)
        return
    ps = shutil.which("powershell.exe") or shutil.which("pwsh.exe") or "powershell.exe"
    command = [
        ps,
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script),
        "-Jobs",
        str(jobs_path),
        "-OutDir",
        str(ICON_DIR),
    ]
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            timeout=120,
            creationflags=CREATE_NO_WINDOW,
        )
        if completed.returncode != 0:
            err = (completed.stderr or b"").decode("utf-8", errors="replace").strip()
            log.warning("Extraction d'icônes : code %s %s", completed.returncode, err[:500])
    except Exception as exc:
        log.warning("Extraction d'icônes impossible : %s", exc)
        return
    if not result_path.is_file():
        log.warning("Extraction d'icônes : aucun résultat")
        return
    try:
        results = json.loads(result_path.read_text(encoding="utf-8-sig"))
        if isinstance(results, dict):
            results = [results]
        ok = sum(1 for item in results if item.get("ok"))
        bad = [item.get("id") for item in results if not item.get("ok")]
        log.info("Icônes : %d extraite(s)%s", ok, (" — échecs : " + ", ".join(str(x) for x in bad)) if bad else "")
    except Exception as exc:
        log.warning("Résultat d'icônes illisible : %s", exc)


def ensure_icons(apps: list[dict]) -> None:
    with ICON_LOCK:
        jobs: list[dict] = []
        copies: list[tuple[Path, Path]] = []
        for app in apps:
            source = app.get("_icon_source")
            if not source:
                continue
            src = Path(source)
            try:
                if not src.is_file():
                    continue
                src_stat = src.stat()
            except OSError:
                continue
            out = safe_icon_path(app["id"])
            try:
                if out.is_file() and out.stat().st_size > 64 and out.stat().st_mtime >= src_stat.st_mtime - 1:
                    continue
            except OSError:
                pass
            if app.get("_icon_copy"):
                copies.append((src, out))
            else:
                jobs.append({"id": app["id"], "path": str(src), "target": str(out)})
        for src, out in copies:
            try:
                shutil.copyfile(src, out)
                log.info("Icône copiée pour %s", out.name)
            except OSError as exc:
                log.warning("Copie d'icône impossible (%s) : %s", src, exc)
        run_icon_jobs(jobs)


def resolve_icon(app: dict) -> Path | None:
    if not app.get("_icon_source") and app["category"] == "game" and app.get("source") == "Steam":
        exe = find_game_exe(app.get("_folder"))
        if exe:
            app["_icon_source"] = str(exe)
    if app.get("_icon_source"):
        ensure_icons([app])
    path = safe_icon_path(app["id"])
    try:
        if path.is_file() and path.stat().st_size > 64:
            return path
    except OSError:
        pass
    return None


ART_FILES = {
    "cover": ("library_600x900.jpg", "header.jpg"),
    "hero": ("library_hero.jpg", "header.jpg"),
    "header": ("header.jpg",),
}


def get_art(steam_id: str, kind: str) -> Path | None:
    if not steam_id.isdigit() or kind not in ART_FILES:
        return None
    cache_path = ART_DIR / f"{steam_id}_{kind}.jpg"
    try:
        if cache_path.is_file() and cache_path.stat().st_size > 1024:
            return cache_path
    except OSError:
        pass
    key = (steam_id, kind)
    with ART_MISSING_LOCK:
        if key in ART_MISSING:
            return None

    url_base = "https://cdn.cloudflare.steamstatic.com/steam/apps/" + steam_id + "/"
    got_http_404 = False
    network_error = False
    for filename in ART_FILES[kind]:
        url = url_base + filename
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OMNI/1.0",
                "Accept": "image/jpeg,image/png;q=0.9,*/*;q=0.5",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                content_type = (response.headers.get("Content-Type") or "").lower()
                if "image" not in content_type:
                    continue
                data = response.read(8 * 1024 * 1024 + 1)
                if len(data) > 8 * 1024 * 1024 or len(data) < 1024:
                    continue
                tmp = cache_path.with_suffix(".tmp")
                tmp.write_bytes(data)
                os.replace(tmp, cache_path)
                log.debug("Jaquette récupérée : %s (%s)", cache_path.name, content_type)
                return cache_path
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                got_http_404 = True
            else:
                network_error = True
            continue
        except Exception as exc:
            network_error = True
            log.debug("Jaquette indisponible %s : %s", url, exc)
            continue
    if got_http_404 and not network_error:
        with ART_MISSING_LOCK:
            ART_MISSING.add(key)
    return None


# --------------------------------------------------------------------------- #
#  État de la bibliothèque
# --------------------------------------------------------------------------- #

class AppState:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.apps: list[dict] = []
        self.featured_ids: list[str] = []
        self.hidden_items: list[dict] = []
        self.custom_items: list[dict] = []
        self.last_launched: str | None = None
        self.generated = 0
        self.user = os.environ.get("USERNAME") or (getpass.getuser() if IS_WINDOWS else "joueur")

    def _install(self, apps: list[dict], config: dict) -> None:
        for app in apps:
            app["_favorite"] = app["id"] in config["favorites"]
            app["_hidden"] = app["id"] in config["hidden"]
        games = [app for app in apps if app["category"] == "game"]
        applications = [app for app in apps if app["category"] == "app"]
        games.sort(key=lambda item: item["name"].casefold())
        built_in = [app for app in applications if not app.get("_custom")]
        custom = sorted(
            (app for app in applications if app.get("_custom")),
            key=lambda item: item["name"].casefold(),
        )
        self.apps = games + built_in + custom
        self.last_launched = config.get("last_launched")
        self.hidden_items = sorted(
            (
                {
                    "id": app["id"],
                    "name": app["name"],
                    "category": app["category"],
                    "source": app["source"],
                }
                for app in self.apps
                if app["_hidden"]
            ),
            key=lambda item: item["name"].casefold(),
        )
        self.custom_items = [
            {"id": app["id"], "name": app["name"], "category": app["category"]}
            for app in self.apps
            if app.get("_custom")
        ]
        self.featured_ids = choose_featured(self.apps, self.last_launched)
        self.generated = int(time.time())

    def refresh(self) -> None:
        config = load_config()
        apps = detect_all()
        for entry in config["custom_apps"]:
            apps.append(custom_app_object(entry))
        with self.lock:
            self._install(apps, config)
        ensure_icons([app for app in self.apps if not app["_hidden"]])

    def find(self, app_id: str) -> dict | None:
        with self.lock:
            return next((app for app in self.apps if app["id"] == app_id), None)

    def steam_ids(self) -> set[str]:
        with self.lock:
            return {str(app["steam_id"]) for app in self.apps if app.get("steam_id")}

    def set_favorite(self, app_id: str, value: bool) -> bool:
        with self.lock:
            app = next((item for item in self.apps if item["id"] == app_id), None)
            if not app:
                return False
            config = load_config()
            favorites = config["favorites"]
            if value and app_id not in favorites:
                favorites.append(app_id)
            if not value and app_id in favorites:
                favorites.remove(app_id)
            save_config(config)
            app["_favorite"] = value
            return True

    def set_hidden(self, app_id: str, value: bool) -> bool:
        with self.lock:
            app = next((item for item in self.apps if item["id"] == app_id), None)
            if not app:
                return False
            config = load_config()
            hidden = config["hidden"]
            if value and app_id not in hidden:
                hidden.append(app_id)
            if not value and app_id in hidden:
                hidden.remove(app_id)
            save_config(config)
            app["_hidden"] = value
            self.hidden_items = sorted(
                (
                    {
                        "id": item["id"],
                        "name": item["name"],
                        "category": item["category"],
                        "source": item["source"],
                    }
                    for item in self.apps
                    if item["_hidden"]
                ),
                key=lambda item: item["name"].casefold(),
            )
            self.featured_ids = choose_featured(self.apps, self.last_launched)
            return True

    def mark_launched(self, app: dict) -> None:
        if app["category"] != "game":
            return
        with self.lock:
            self.last_launched = app["id"]
            config = load_config()
            config["last_launched"] = app["id"]
            save_config(config)

    def add_custom_entry(self, entry: dict) -> None:
        app = custom_app_object(entry)
        with self.lock:
            self.apps.append(app)
            games = [item for item in self.apps if item["category"] == "game"]
            games.sort(key=lambda item: item["name"].casefold())
            applications = [item for item in self.apps if item["category"] == "app"]
            built_in = [item for item in applications if not item.get("_custom")]
            custom = sorted(
                (item for item in applications if item.get("_custom")),
                key=lambda item: item["name"].casefold(),
            )
            self.apps = games + built_in + custom
            app["_favorite"] = False
            app["_hidden"] = False
            self.custom_items = [
                {"id": item["id"], "name": item["name"], "category": item["category"]}
                for item in self.apps
                if item.get("_custom")
            ]
        ensure_icons([app])

    def remove_custom(self, app_id: str) -> bool:
        with self.lock:
            config = load_config()
            before = len(config["custom_apps"])
            config["custom_apps"] = [item for item in config["custom_apps"] if item["id"] != app_id]
            if len(config["custom_apps"]) == before:
                return False
            config["favorites"] = [item for item in config["favorites"] if item != app_id]
            config["hidden"] = [item for item in config["hidden"] if item != app_id]
            if config.get("last_launched") == app_id:
                config["last_launched"] = None
            save_config(config)
            if self.last_launched == app_id:
                self.last_launched = None
            self.apps = [item for item in self.apps if item["id"] != app_id]
            self.custom_items = [item for item in self.custom_items if item["id"] != app_id]
            self.hidden_items = [item for item in self.hidden_items if item["id"] != app_id]
            try:
                safe_icon_path(app_id).unlink(missing_ok=True)
            except OSError:
                pass
            return True

    def snapshot(self) -> dict:
        config = load_config()
        with self.lock:
            visible = [app for app in self.apps if not app["_hidden"]]
            visible_ids = {app["id"] for app in visible}
            games = [app for app in visible if app["category"] == "game"]
            applications = [app for app in visible if app["category"] == "app"]
            steam_count = sum(1 for app in games if app["source"] == "Steam")
            epic_count = sum(1 for app in games if app["source"] == "Epic Games")
            favorites = sum(1 for app in visible if app["_favorite"])
            featured = [app_id for app_id in self.featured_ids if app_id in visible_ids]
            accounts = accounts_public(config)
            discord_connected = bool(accounts["discord"]["connected"])
            return {
                "apps": [public_app(app) for app in visible],
                "featured": featured,
                "hidden": list(self.hidden_items),
                "custom": list(self.custom_items),
                "lastLaunched": self.last_launched,
                "user": self.user,
                "version": VERSION,
                "generatedAt": self.generated,
                "web": [web_service_public(entry) for entry in WEB_SERVICES],
                "accounts": accounts,
                "social": social_public(config, accounts["discord"]),
                "onboarding": {
                    "required": not discord_connected,
                    "discordConnected": discord_connected,
                    "version": 1,
                },
                "theme": theme_public(config["theme"]),
                "background": background_public(config["background"]),
                "meta": {
                    "games": len(games),
                    "apps": len(applications),
                    "steam": steam_count,
                    "epic": epic_count,
                    "other": max(0, len(games) - steam_count - epic_count),
                    "favorites": favorites,
                    "web": sum(1 for entry in WEB_SERVICES if entry.get("kind") != "browser"),
                },
            }


def theme_public(theme: dict) -> dict:
    return {
        "active": theme["active"],
        "accent": theme["accent"],
        "accent2": theme["accent2"],
        "presets": [
            {"id": key, "accent": value[0], "accent2": value[1]}
            for key, value in ACCENT_PRESETS.items()
        ],
        "themes": [
            {
                "id": entry["id"],
                "name": entry["name"],
                "accent": entry["accent"],
                "accent2": entry["accent2"],
            }
            for entry in theme["themes"]
        ],
    }


def background_public(background: dict) -> dict:
    return {
        "mode": background["mode"],
        "motion": background["motion"],
        "dim": background["dim"],
        "interval": background["interval"],
        "images": [
            {
                "name": name,
                "url": "/api/background/" + urllib.parse.quote(name),
            }
            for name in background["images"]
        ],
    }


def public_app(app: dict) -> dict:
    return {
        "id": app["id"],
        "name": app["name"],
        "category": app["category"],
        "source": app["source"],
        "sub": app.get("sub", ""),
        "size": int(app.get("size") or 0),
        "steamId": app.get("steam_id"),
        "favorite": bool(app.get("_favorite")),
        "custom": bool(app.get("_custom")),
        "icon": "/api/icon/" + urllib.parse.quote(app["id"]),
        "color": app.get("color", "#8b5cf6"),
        "sourceColor": source_color(app.get("source", "")),
        "added": int(app.get("added") or 0),
    }


def choose_featured(apps: list[dict], last_launched: str | None) -> list[str]:
    visible_games = [app for app in apps if app["category"] == "game" and not app["_hidden"]]
    by_id = {app["id"]: app for app in visible_games}
    result: list[str] = []

    def add(app: dict | None) -> None:
        if app and app["id"] not in result:
            result.append(app["id"])

    if last_launched in by_id:
        add(by_id[last_launched])
    for app in sorted(
        (item for item in visible_games if item["_favorite"]),
        key=lambda item: (-int(item.get("size") or 0), item["name"].casefold()),
    ):
        add(app)
        if len(result) >= 6:
            break
    for app in sorted(
        (item for item in visible_games if int(item.get("size") or 0) > 0),
        key=lambda item: -int(item.get("size") or 0),
    ):
        if len(result) >= 6:
            break
        add(app)
    for app in sorted(visible_games, key=lambda item: item["name"].casefold()):
        if len(result) >= 6:
            break
        add(app)
    return result


STATE = AppState()


# --------------------------------------------------------------------------- #
#  Lancement
# --------------------------------------------------------------------------- #

class LaunchError(Exception):
    pass


def launch_action(app: dict) -> None:
    action = app.get("_launch") or {}
    kind = action.get("type")
    log.info("Lancement de %s (%s)", app["name"], kind)
    try:
        if kind == "steam":
            os.startfile(f"steam://rungameid/{action['value']}")
            return
        if kind == "uri":
            os.startfile(str(action["value"]))
            return
        if kind == "aumid":
            subprocess.Popen(
                ["explorer.exe", "shell:AppsFolder\\" + str(action["value"])],
                close_fds=True,
            )
            return
        if kind == "exe":
            path = Path(str(action.get("path") or ""))
            if not path.is_file():
                raise LaunchError("Le fichier de lancement est introuvable. Vérifie l'installation.")
            if path.suffix.lower() != ".exe":
                os.startfile(str(path))
                return
            args = str(action.get("args") or "").strip()
            command = subprocess.list2cmdline([str(path)])
            if args:
                command += " " + args
            subprocess.Popen(
                command,
                cwd=str(path.parent),
                close_fds=True,
                creationflags=CREATE_NO_WINDOW,
            )
            return
        raise LaunchError("Action de lancement inconnue.")
    except LaunchError:
        raise
    except OSError as exc:
        raise LaunchError(f"Impossible de lancer {app['name']} : {exc.strerror or exc}") from exc
    except Exception as exc:
        raise LaunchError(f"Impossible de lancer {app['name']} : {exc}") from exc
# --------------------------------------------------------------------------- #
#  Serveur HTTP local
# --------------------------------------------------------------------------- #

LOOPBACK_NAMES = {"127.0.0.1", "localhost", "::1"}


class OmniHandler(BaseHTTPRequestHandler):
    server_version = "OMNI/" + VERSION
    sys_version = ""

    # -- journalisation ---------------------------------------------------- #
    def log_message(self, fmt: str, *args) -> None:
        # Ne journalise jamais la chaîne de requête : elle peut contenir un code OAuth.
        try:
            path = urllib.parse.urlsplit(self.path).path
        except Exception:
            path = ""
        log.debug("%s %s %s", self.address_string(), self.command, path)

    def handle(self) -> None:
        try:
            super().handle()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass

    # -- réponses ---------------------------------------------------------- #
    def _security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")

    def _send_bytes(
        self,
        payload: bytes,
        content_type: str,
        status: int = 200,
        cache: str = "no-store",
        html: bool = False,
        extra: dict | None = None,
    ) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", cache)
            self._security_headers()
            if html:
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                    "img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; "
                    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
                )
            if extra:
                for key, value in extra.items():
                    self.send_header(key, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_json(self, payload: dict, status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(data, "application/json; charset=utf-8", status=status)

    def _send_error_json(self, message: str, status: int = 400) -> None:
        self._send_json({"ok": False, "error": message}, status=status)

    # -- validation -------------------------------------------------------- #
    def _check_host(self) -> bool:
        host = (self.headers.get("Host") or "").strip().lower()
        allowed = {f"{name}:{PORT}" for name in LOOPBACK_NAMES}
        if host not in allowed:
            log.warning("Hôte refusé : %r", host)
            self._send_error_json("Accès refusé.", HTTPStatus.FORBIDDEN)
            return False
        return True

    def _check_post(self) -> bool:
        if not self._check_host():
            return False
        token = self.headers.get("X-Omni-Token") or ""
        if not secrets.compare_digest(token, TOKEN):
            self._send_error_json("Session expirée. Recharge la page.", HTTPStatus.UNAUTHORIZED)
            return False
        origin = (self.headers.get("Origin") or "").strip().rstrip("/")
        if origin:
            allowed = {
                f"http://127.0.0.1:{PORT}",
                f"http://localhost:{PORT}",
                f"http://[::1]:{PORT}",
            }
            if origin.lower() not in allowed:
                log.warning("Origine refusée : %r", origin)
                self._send_error_json("Origine refusée.", HTTPStatus.FORBIDDEN)
                return False
        return True

    def _read_json(self) -> dict | None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > 128_000:
            self._send_error_json("Requête trop volumineuse.", HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            return None
        try:
            raw = self.rfile.read(length) if length > 0 else b"{}"
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError
            return data
        except Exception:
            self._send_error_json("Requête invalide.")
            return None

    # -- GET --------------------------------------------------------------- #
    def do_GET(self) -> None:
        if not self._check_host():
            return
        parsed = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parsed.path)
        try:
            if path == "/api/health":
                self._send_json({"app": "omni", "version": VERSION})
                return
            if path == "/api/state":
                self._send_json({"ok": True, "state": STATE.snapshot()})
                return
            if path == "/api/discord/status":
                self._send_json({"ok": True, "accounts": accounts_public()})
                return
            if path == "/api/social":
                config = load_config()
                self._send_json({"ok": True, "social": social_public(config)})
                return
            if path == "/api/discord/avatar":
                self._serve_discord_avatar()
                return
            if path == "/oauth/discord":
                self._discord_callback(urllib.parse.parse_qs(parsed.query))
                return
            if path.startswith("/api/icon/"):
                self._serve_icon(path[len("/api/icon/"):])
                return
            if path.startswith("/api/background/"):
                self._serve_background(path[len("/api/background/"):])
                return
            if path.startswith("/api/art/"):
                self._serve_art(path[len("/api/art/"):])
                return
            if path in {"/", "/index.html"}:
                self._serve_index()
                return
            if path == "/favicon.ico":
                self._serve_static("omni.ico")
                return
            if path.startswith("/api/"):
                self._send_error_json("Introuvable.", HTTPStatus.NOT_FOUND)
                return
            self._serve_static(path.lstrip("/"))
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            log.exception("Erreur GET %s", path)
            try:
                self._send_error_json("Erreur interne.", HTTPStatus.INTERNAL_SERVER_ERROR)
            except Exception:
                pass

    def do_HEAD(self) -> None:
        self.do_GET()

    # -- POST -------------------------------------------------------------- #
    def do_POST(self) -> None:
        if not self._check_post():
            return
        path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        data = self._read_json()
        if data is None:
            return
        try:
            if path == "/api/ping":
                self._touch_ping()
                self._send_json({"ok": True})
                return
            if path == "/api/launch":
                self._action_launch(data)
                return
            if path == "/api/web/open":
                self._action_web_open(data)
                return
            if path == "/api/discord/config":
                self._action_discord_config(data)
                return
            if path == "/api/discord/start":
                self._action_discord_start()
                return
            if path == "/api/discord/refresh":
                self._action_discord_refresh()
                return
            if path == "/api/discord/logout":
                self._action_discord_logout()
                return
            if path == "/api/social/add":
                self._action_social("add", data)
                return
            if path == "/api/social/respond":
                self._action_social("respond", data)
                return
            if path == "/api/social/remove":
                self._action_social("remove", data)
                return
            if path == "/api/social/retry":
                self._action_social("retry", data)
                return
            if path == "/api/social/presence":
                self._action_social("presence", data)
                return
            if path == "/api/social/config":
                self._action_social("config", data)
                return
            if path == "/api/favorite":
                self._action_favorite(data)
                return
            if path == "/api/hide":
                self._action_hide(data)
                return
            if path == "/api/custom/add":
                self._action_custom_add(data)
                return
            if path == "/api/custom/remove":
                self._action_custom_remove(data)
                return
            if path == "/api/rescan":
                self._action_rescan()
                return
            if path == "/api/browse":
                self._action_browse()
                return
            if path == "/api/theme/apply":
                self._action_theme_apply(data)
                return
            if path == "/api/theme/save":
                self._action_theme_save(data)
                return
            if path == "/api/theme/delete":
                self._action_theme_delete(data)
                return
            if path == "/api/background/pick":
                self._action_background_pick()
                return
            if path == "/api/background/remove":
                self._action_background_remove(data)
                return
            if path == "/api/background/settings":
                self._action_background_settings(data)
                return
            if path == "/api/shortcut":
                self._action_shortcut()
                return
            if path == "/api/openfolder":
                os.startfile(str(BASE_DIR))
                self._send_json({"ok": True})
                return
            if path == "/api/quit":
                self._send_json({"ok": True})
                threading.Thread(
                    target=lambda: (time.sleep(0.45), request_shutdown(kill_chrome=True)),
                    daemon=True,
                ).start()
                return
            self._send_error_json("Action inconnue.", HTTPStatus.NOT_FOUND)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            log.exception("Erreur POST %s", path)
            try:
                self._send_error_json("Erreur interne.", HTTPStatus.INTERNAL_SERVER_ERROR)
            except Exception:
                pass

    def _touch_ping(self) -> None:
        global LAST_PING, PING_SEEN
        LAST_PING = time.time()
        PING_SEEN = True

    # -- actions ----------------------------------------------------------- #
    def _action_launch(self, data: dict) -> None:
        app_id = str(data.get("id") or "")
        app = STATE.find(app_id)
        if not app:
            self._send_error_json("Élément introuvable.", HTTPStatus.NOT_FOUND)
            return
        if app["_hidden"]:
            self._send_error_json("Cet élément est masqué.", HTTPStatus.BAD_REQUEST)
            return
        try:
            launch_action(app)
        except LaunchError as exc:
            log.warning("Échec du lancement de %s : %s", app["name"], exc)
            self._send_error_json(str(exc), HTTPStatus.BAD_REQUEST)
            return
        STATE.mark_launched(app)
        presence_note_launch(app)
        self._send_json({"ok": True, "launched": app["name"]})

    def _action_web_open(self, data: dict) -> None:
        service_id = str(data.get("id") or "")
        raw_url = str(data.get("url") or "").strip()
        try:
            if service_id:
                service = next((entry for entry in WEB_SERVICES if entry["id"] == service_id), None)
                if not service:
                    self._send_error_json("Service inconnu.", HTTPStatus.NOT_FOUND)
                    return
                open_web_window(service["url"], browser=service.get("kind") == "browser")
                self._send_json(
                    {
                        "ok": True,
                        "name": service["name"],
                        "mode": service.get("kind", "service"),
                    }
                )
                return
            if raw_url:
                url = normalize_web_url(raw_url)
                open_web_window(url, browser=True)
                hostname = urllib.parse.urlsplit(url).netloc or url
                self._send_json({"ok": True, "name": hostname, "mode": "browser"})
                return
            raise LaunchError("Choisis un service ou saisis une adresse web.")
        except LaunchError as exc:
            self._send_error_json(str(exc), HTTPStatus.BAD_REQUEST)

    def _action_discord_config(self, data: dict) -> None:
        requested = str(data.get("clientId") or "").strip()
        if requested and not DISCORD_CLIENT_ID.fullmatch(requested):
            self._send_error_json(
                "Application ID invalide. Copie l'identifiant numérique depuis le portail Discord."
            )
            return
        client_id = requested or DISCORD_DEFAULT_CLIENT_ID
        config = load_config()
        previous = str(config.get("discord", {}).get("client_id") or "")
        if client_id != previous:
            config["discord"]["client_id"] = client_id
            save_config(config)
            with DISCORD_SYNC_LOCK:
                _accounts_clear()
            log.info(
                "Application Discord %s",
                "OMNI par défaut"
                if client_id == DISCORD_DEFAULT_CLIENT_ID
                else "personnalisée",
            )
        self._send_json({"ok": True, "state": STATE.snapshot()})

    def _action_discord_start(self) -> None:
        client_id = discord_client_id()
        if not client_id:
            self._send_error_json("Ajoute d'abord l'identifiant de ton application Discord.")
            return
        state, challenge = discord_pending_create(client_id)
        url = discord_authorize_url(client_id, state, challenge)
        try:
            opened = webbrowser.open(url, new=2)
        except Exception:
            opened = False
        if not opened:
            self._send_error_json(
                "Impossible d'ouvrir ton navigateur. Vérifie ton navigateur par défaut puis réessaie."
            )
            return
        log.info("Connexion Discord ouverte dans le navigateur")
        self._send_json({"ok": True})

    def _action_discord_refresh(self) -> None:
        try:
            payload = discord_sync()
        except DiscordAuthError as exc:
            with DISCORD_SYNC_LOCK:
                _accounts_clear()
            self._send_json(
                {"ok": False, "error": str(exc), "state": STATE.snapshot()},
                status=HTTPStatus.UNAUTHORIZED,
            )
            return
        except DiscordError as exc:
            self._send_error_json(str(exc), HTTPStatus.BAD_GATEWAY)
            return
        connections = payload.get("connections") if isinstance(payload.get("connections"), list) else []
        log.info("Comptes Discord actualisés (%d lien(s))", len(connections))
        self._send_json({"ok": True, "state": STATE.snapshot()})

    def _action_discord_logout(self) -> None:
        discord_logout()
        social_reset_session("Connecte ton compte Discord pour retrouver tes amis.")
        SOCIAL_WAKE.set()
        log.info("Compte Discord déconnecté d'OMNI")
        self._send_json({"ok": True, "state": STATE.snapshot()})

    def _action_social(self, action: str, data: dict) -> None:
        config = load_config()
        if action == "config":
            candidate = normalize_social_url(data.get("serverUrl"))
            if str(data.get("serverUrl") or "").strip() and not candidate:
                self._send_error_json("Adresse invalide. Utilise http:// ou https:// suivi du serveur.")
                return
            previous = str(config.get("social", {}).get("server_url") or "")
            config["social"]["server_url"] = candidate
            save_config(config)
            if candidate != previous:
                social_reset_session("")
            SOCIAL_WAKE.set()
            self._send_json({"ok": True, "social": social_public(config)})
            return
        if action == "presence":
            config["social"]["share_presence"] = bool(data.get("share"))
            save_config(config)
            SOCIAL_WAKE.set()
            log.info("Partage de présence : %s", "activé" if config["social"]["share_presence"] else "désactivé")
            self._send_json({"ok": True, "social": social_public(config)})
            return
        if action == "retry":
            social_reset_session("")
            SOCIAL_WAKE.set()
            self._send_json({"ok": True, "social": social_public(config)})
            return

        base = social_server_url(config)
        with SOCIAL_LOCK:
            session = SOCIAL_SESSION or _social_load()
        token = str(session.get("token") or "")
        if not base or not _social_session_valid(session, base):
            SOCIAL_WAKE.set()
            self._send_error_json(
                "La connexion sociale n'est pas encore prête. Réessaie dans quelques secondes.",
                HTTPStatus.SERVICE_UNAVAILABLE,
            )
            return
        messages = {
            "add": ("/v1/friends/request", {"username": str(data.get("username") or "").strip()}),
            "respond": (
                "/v1/friends/respond",
                {"id": str(data.get("id") or ""), "accept": bool(data.get("accept"))},
            ),
            "remove": ("/v1/friends/remove", {"id": str(data.get("id") or "")}),
        }
        if action not in messages:
            self._send_error_json("Action sociale inconnue.", HTTPStatus.NOT_FOUND)
            return
        path, body = messages[action]
        try:
            result = _social_request("POST", path, body, token=token, base=base)
        except SocialAuthError:
            social_reset_session("Ta session sociale a expiré. Reconnecte ton compte Discord.")
            SOCIAL_WAKE.set()
            self._send_error_json(
                "Ta session sociale a expiré. Reconnecte ton compte Discord.", HTTPStatus.UNAUTHORIZED
            )
            return
        except SocialError as exc:
            status = HTTPStatus.BAD_GATEWAY if not exc.status else HTTPStatus.BAD_REQUEST
            self._send_error_json(str(exc), status)
            return
        _social_apply(result)
        self._send_json(
            {
                "ok": True,
                "message": str(result.get("message") or ""),
                "social": social_public(config),
            }
        )


    def _serve_discord_avatar(self) -> None:
        try:
            data = DISCORD_AVATAR_PATH.read_bytes()
        except OSError:
            self._send_error_json("Avatar introuvable.", HTTPStatus.NOT_FOUND)
            return
        if not data or len(data) > DISCORD_AVATAR_VERSION_MAX:
            self._send_error_json("Avatar introuvable.", HTTPStatus.NOT_FOUND)
            return
        self._send_bytes(data, "image/png", cache="private, max-age=300")

    def _discord_callback(self, query: dict[str, list[str]]) -> None:
        def first(name: str) -> str:
            values = query.get(name)
            return values[0] if values else ""

        if first("error"):
            self._send_bytes(
                discord_oauth_page(
                    False,
                    "Connexion annulée",
                    "La connexion Discord a été annulée. Tu peux réessayer depuis OMNI.",
                ),
                "text/html; charset=utf-8",
                cache="no-store",
                html=True,
            )
            return

        issuer = first("iss")
        if issuer and issuer != "https://discord.com":
            self._send_bytes(
                discord_oauth_page(
                    False,
                    "Réponse refusée",
                    "La réponse ne vient pas de Discord. Réessaie depuis OMNI.",
                ),
                "text/html; charset=utf-8",
                cache="no-store",
                html=True,
            )
            return

        entry = discord_pending_take(first("state"))
        code = first("code")
        if not entry or not code:
            self._send_bytes(
                discord_oauth_page(
                    False,
                    "Connexion expirée",
                    "Cette connexion a expiré ou a déjà été utilisée. Relance-la depuis OMNI.",
                ),
                "text/html; charset=utf-8",
                cache="no-store",
                html=True,
            )
            return

        try:
            discord_connect(
                code,
                str(entry.get("verifier") or ""),
                str(entry.get("redirect_uri") or ""),
                str(entry.get("client_id") or ""),
            )
        except DiscordError as exc:
            with DISCORD_SYNC_LOCK:
                _accounts_clear()
            self._send_bytes(
                discord_oauth_page(False, "Connexion impossible", str(exc)),
                "text/html; charset=utf-8",
                cache="no-store",
                html=True,
            )
            return
        except Exception:
            log.exception("Erreur pendant la connexion Discord")
            with DISCORD_SYNC_LOCK:
                _accounts_clear()
            self._send_bytes(
                discord_oauth_page(
                    False,
                    "Connexion impossible",
                    "Une erreur inattendue est survenue. Réessaie depuis OMNI.",
                ),
                "text/html; charset=utf-8",
                cache="no-store",
                html=True,
            )
            return

        show_omni_window()
        log.info("Compte Discord connecté")
        self._send_bytes(
            discord_oauth_page(
                True,
                "Discord connecté",
                "Tes comptes liés sont maintenant visibles dans OMNI.",
            ),
            "text/html; charset=utf-8",
            cache="no-store",
            html=True,
        )

    def _action_favorite(self, data: dict) -> None:
        app_id = str(data.get("id") or "")
        value = bool(data.get("value"))
        if not STATE.set_favorite(app_id, value):
            self._send_error_json("Élément introuvable.", HTTPStatus.NOT_FOUND)
            return
        self._send_json({"ok": True, "state": STATE.snapshot()})

    def _action_hide(self, data: dict) -> None:
        app_id = str(data.get("id") or "")
        value = bool(data.get("value"))
        if not STATE.set_hidden(app_id, value):
            self._send_error_json("Élément introuvable.", HTTPStatus.NOT_FOUND)
            return
        self._send_json({"ok": True, "state": STATE.snapshot()})

    def _action_custom_add(self, data: dict) -> None:
        name = clean_name(str(data.get("name") or ""))[:70]
        raw_path = str(data.get("path") or "").strip().strip('"')
        args = str(data.get("args") or "").strip()[:600]
        category = "app" if data.get("category") == "app" else "game"
        if not raw_path:
            self._send_error_json("Choisis un fichier à lancer.")
            return
        if len(raw_path) > 1024:
            self._send_error_json("Chemin trop long.")
            return
        path = Path(raw_path)
        try:
            if not path.is_file():
                self._send_error_json("Ce fichier n'existe pas.")
                return
        except OSError:
            self._send_error_json("Chemin invalide.")
            return
        if not name:
            name = path.stem
        entry = {
            "id": "custom_" + uuid.uuid4().hex[:10],
            "name": name,
            "path": str(path),
            "args": args,
            "category": category,
            "added": int(time.time()),
        }
        config = load_config()
        config["custom_apps"].append(entry)
        save_config(config)
        STATE.add_custom_entry(entry)
        log.info("Ajout personnalisé : %s (%s)", name, path)
        self._send_json({"ok": True, "state": STATE.snapshot()})

    def _action_custom_remove(self, data: dict) -> None:
        app_id = str(data.get("id") or "")
        if not app_id.startswith("custom_"):
            self._send_error_json("Cet élément n'est pas un ajout personnel.")
            return
        if not STATE.remove_custom(app_id):
            self._send_error_json("Élément introuvable.", HTTPStatus.NOT_FOUND)
            return
        self._send_json({"ok": True, "state": STATE.snapshot()})

    def _action_rescan(self) -> None:
        log.info("Nouveau scan de la bibliothèque…")
        STATE.refresh()
        self._send_json({"ok": True, "state": STATE.snapshot()})

    def _action_theme_apply(self, data: dict) -> None:
        theme_id = str(data.get("id") or "")
        config = load_config()
        theme = config["theme"]
        if theme_id in ACCENT_PRESETS:
            theme["active"] = theme_id
            theme["accent"], theme["accent2"] = ACCENT_PRESETS[theme_id]
        elif theme_id == "custom":
            theme["active"] = "custom"
            theme["accent"] = _hex_color(data.get("accent"), theme["accent"])
            theme["accent2"] = _hex_color(data.get("accent2"), theme["accent2"])
        else:
            entry = next((item for item in theme["themes"] if item["id"] == theme_id), None)
            if not entry:
                self._send_error_json("Thème introuvable.", HTTPStatus.NOT_FOUND)
                return
            theme["active"] = entry["id"]
            theme["accent"] = entry["accent"]
            theme["accent2"] = entry["accent2"]
        save_config(config)
        self._send_json({"ok": True, "state": STATE.snapshot()})

    def _action_theme_save(self, data: dict) -> None:
        config = load_config()
        theme = config["theme"]
        name = clean_name(str(data.get("name") or ""))[:32] or "Mon thème"
        accent = _hex_color(data.get("accent"), theme["accent"])
        accent2 = _hex_color(data.get("accent2"), theme["accent2"])
        entry = next(
            (item for item in theme["themes"] if item["name"].casefold() == name.casefold()),
            None,
        )
        updated = entry is not None
        if entry:
            entry["accent"] = accent
            entry["accent2"] = accent2
        else:
            if len(theme["themes"]) >= MAX_THEMES:
                self._send_error_json(
                    "Tu as atteint la limite de thèmes enregistrés. Supprime-en un pour continuer."
                )
                return
            entry = {
                "id": "theme_" + uuid.uuid4().hex[:10],
                "name": name,
                "accent": accent,
                "accent2": accent2,
            }
            theme["themes"].append(entry)
        theme["active"] = entry["id"]
        theme["accent"] = accent
        theme["accent2"] = accent2
        save_config(config)
        self._send_json(
            {
                "ok": True,
                "id": entry["id"],
                "updated": updated,
                "state": STATE.snapshot(),
            }
        )

    def _action_theme_delete(self, data: dict) -> None:
        theme_id = str(data.get("id") or "")
        config = load_config()
        theme = config["theme"]
        before = len(theme["themes"])
        theme["themes"] = [item for item in theme["themes"] if item["id"] != theme_id]
        if len(theme["themes"]) == before:
            self._send_error_json("Thème introuvable.", HTTPStatus.NOT_FOUND)
            return
        if theme["active"] == theme_id:
            theme["active"] = "custom"
        save_config(config)
        self._send_json({"ok": True, "state": STATE.snapshot()})

    def _action_background_settings(self, data: dict) -> None:
        config = load_config()
        background = config["background"]
        images = background["images"]
        mode = str(data.get("mode") or background["mode"])
        if mode not in {"none", "photo", "slideshow"}:
            self._send_error_json("Mode de fond invalide.")
            return
        if mode != "none" and not images:
            self._send_error_json("Ajoute d'abord une photo de fond.")
            return
        background["mode"] = mode
        background["motion"] = bool(data.get("motion", background["motion"]))
        background["dim"] = _clamp_int(data.get("dim"), 0, 90, background["dim"])
        background["interval"] = _clamp_int(
            data.get("interval"), 6, 60, background["interval"]
        )
        save_config(config)
        self._send_json({"ok": True, "state": STATE.snapshot()})

    def _action_background_remove(self, data: dict) -> None:
        name = str(data.get("name") or "")
        config = load_config()
        background = config["background"]
        if name not in background["images"]:
            self._send_error_json("Photo introuvable.", HTTPStatus.NOT_FOUND)
            return
        background["images"] = [item for item in background["images"] if item != name]
        if not background["images"]:
            background["mode"] = "none"
        elif background["mode"] == "slideshow" and len(background["images"]) < 2:
            background["mode"] = "photo"
        if BACKGROUND_NAME.fullmatch(name):
            try:
                (BACKGROUND_DIR / name).unlink(missing_ok=True)
            except OSError:
                log.warning("Impossible de supprimer la photo de fond %s", name)
        save_config(config)
        self._send_json({"ok": True, "state": STATE.snapshot()})

    def _action_background_pick(self) -> None:
        config = load_config()
        background = config["background"]
        remaining = MAX_BACKGROUNDS - len(background["images"])
        if remaining <= 0:
            self._send_error_json(
                f"Tu as déjà {MAX_BACKGROUNDS} photos. Retire-en une avant d'en ajouter d'autres."
            )
            return

        script = TOOLS_DIR / "browse_images.ps1"
        out_file = CACHE_DIR / "background-picker.txt"
        try:
            out_file.unlink(missing_ok=True)
        except OSError:
            pass
        if not script.is_file():
            self._send_error_json("Sélecteur de photos indisponible.")
            return

        ps = shutil.which("powershell.exe") or "powershell.exe"
        try:
            subprocess.run(
                [
                    ps,
                    "-NoProfile",
                    "-STA",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(script),
                    "-OutFile",
                    str(out_file),
                ],
                capture_output=True,
                timeout=300,
                creationflags=CREATE_NO_WINDOW,
            )
        except Exception as exc:
            self._send_error_json(f"Impossible d'ouvrir le sélecteur : {exc}")
            return

        selected: list[str] = []
        try:
            if out_file.is_file():
                selected = [
                    line.strip()
                    for line in out_file.read_text(encoding="utf-8-sig").splitlines()
                    if line.strip()
                ]
        except OSError:
            selected = []
        try:
            out_file.unlink(missing_ok=True)
        except OSError:
            pass

        if not selected:
            self._send_json({"ok": True, "canceled": True, "state": STATE.snapshot()})
            return

        added = 0
        skipped = 0
        for raw_path in selected[:remaining]:
            source = Path(raw_path)
            try:
                if not source.is_file():
                    skipped += 1
                    continue
                suffix = source.suffix.lower()
                if suffix not in BACKGROUND_SUFFIXES or source.stat().st_size > 50 * 1024 * 1024:
                    skipped += 1
                    continue
                target = BACKGROUND_DIR / (uuid.uuid4().hex + suffix)
                shutil.copyfile(source, target)
            except OSError as exc:
                log.warning("Photo de fond ignorée (%s) : %s", raw_path, exc)
                skipped += 1
                continue
            background["images"].append(target.name)
            added += 1

        if not added:
            self._send_error_json(
                "Aucune photo valide n'a été ajoutée. Formats acceptés : JPG, PNG, WEBP, GIF ou BMP (50 Mo max)."
            )
            return

        background["mode"] = "slideshow" if len(background["images"]) > 1 else "photo"
        save_config(config)
        log.info("%s photo(s) de fond ajoutée(s)", added)
        self._send_json(
            {
                "ok": True,
                "added": added,
                "skipped": skipped,
                "state": STATE.snapshot(),
            }
        )

    def _action_browse(self) -> None:
        script = TOOLS_DIR / "browse.ps1"
        out_file = CACHE_DIR / "browse-result.txt"
        try:
            out_file.unlink(missing_ok=True)
        except OSError:
            pass
        if not script.is_file():
            self._send_error_json("Sélecteur de fichiers indisponible.")
            return
        ps = shutil.which("powershell.exe") or "powershell.exe"
        try:
            subprocess.run(
                [
                    ps,
                    "-NoProfile",
                    "-STA",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(script),
                    "-OutFile",
                    str(out_file),
                ],
                capture_output=True,
                timeout=300,
                creationflags=CREATE_NO_WINDOW,
            )
        except Exception as exc:
            self._send_error_json(f"Impossible d'ouvrir le sélecteur : {exc}")
            return
        selected = ""
        try:
            if out_file.is_file():
                selected = out_file.read_text(encoding="utf-8-sig").strip()
        except OSError:
            selected = ""
        try:
            out_file.unlink(missing_ok=True)
        except OSError:
            pass
        self._send_json({"ok": True, "path": selected})

    def _action_shortcut(self) -> None:
        script = TOOLS_DIR / "create_shortcut.ps1"
        result_file = CACHE_DIR / "shortcut-result.txt"
        if not script.is_file():
            self._send_error_json("Création de raccourci indisponible.")
            return
        try:
            result_file.unlink(missing_ok=True)
        except OSError:
            pass
        ps = shutil.which("powershell.exe") or "powershell.exe"
        ico = Path(sys.executable).resolve() if IS_FROZEN else RESOURCE_DIR / "omni.ico"
        if IS_FROZEN:
            target = Path(sys.executable).resolve()
        else:
            native = BASE_DIR / "OMNI.exe"
            target = native if native.is_file() else BASE_DIR / "OMNI.vbs"
        try:
            subprocess.run(
                [
                    ps,
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(script),
                    "-Target",
                    str(target),
                    "-WorkingDir",
                    str(BASE_DIR),
                    "-Icon",
                    str(ico),
                    "-ResultFile",
                    str(result_file),
                ],
                capture_output=True,
                timeout=30,
                creationflags=CREATE_NO_WINDOW,
            )
        except Exception as exc:
            self._send_error_json(f"Impossible de créer le raccourci : {exc}")
            return
        shortcut = ""
        try:
            if result_file.is_file():
                shortcut = result_file.read_text(encoding="utf-8-sig").strip()
        except OSError:
            shortcut = ""
        try:
            result_file.unlink(missing_ok=True)
        except OSError:
            pass
        if shortcut:
            self._send_json({"ok": True, "path": shortcut})
        else:
            self._send_error_json("Le raccourci n'a pas pu être créé.")

    # -- fichiers ---------------------------------------------------------- #
    def _serve_index(self) -> None:
        index = UI_DIR / "index.html"
        try:
            html = index.read_text(encoding="utf-8")
        except OSError:
            self._send_error_json("Interface introuvable.", HTTPStatus.INTERNAL_SERVER_ERROR)
            return
        html = html.replace("__OMNI_TOKEN__", TOKEN).replace("__OMNI_VERSION__", VERSION)
        self._send_bytes(
            html.encode("utf-8"),
            "text/html; charset=utf-8",
            cache="no-store",
            html=True,
        )

    def _serve_static(self, relative: str) -> None:
        if not relative:
            self._serve_index()
            return
        try:
            root = UI_DIR.resolve()
            candidate = (UI_DIR / relative).resolve()
            if candidate != root and root not in candidate.parents:
                self._send_error_json("Accès refusé.", HTTPStatus.FORBIDDEN)
                return
            if not candidate.is_file():
                self._send_error_json("Introuvable.", HTTPStatus.NOT_FOUND)
                return
            data = candidate.read_bytes()
        except OSError:
            self._send_error_json("Introuvable.", HTTPStatus.NOT_FOUND)
            return
        suffix = candidate.suffix.lower()
        content_type = {
            ".css": "text/css; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".html": "text/html; charset=utf-8",
            ".woff2": "font/woff2",
            ".ttf": "font/ttf",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".svg": "image/svg+xml",
            ".ico": "image/x-icon",
            ".txt": "text/plain; charset=utf-8",
        }.get(suffix) or mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        self._send_bytes(data, content_type, cache="no-cache")

    def _serve_icon(self, app_id: str) -> None:
        app = STATE.find(app_id)
        if not app:
            self._send_error_json("Icône introuvable.", HTTPStatus.NOT_FOUND)
            return
        icon = resolve_icon(app)
        if not icon:
            self._send_error_json("Icône indisponible.", HTTPStatus.NOT_FOUND)
            return
        try:
            data = icon.read_bytes()
        except OSError:
            self._send_error_json("Icône illisible.", HTTPStatus.NOT_FOUND)
            return
        self._send_bytes(data, "image/png", cache="no-cache")

    def _serve_background(self, name: str) -> None:
        if not BACKGROUND_NAME.fullmatch(name):
            self._send_error_json("Photo introuvable.", HTTPStatus.NOT_FOUND)
            return
        candidate = (BACKGROUND_DIR / name).resolve()
        if candidate.parent != BACKGROUND_DIR.resolve() or not candidate.is_file():
            self._send_error_json("Photo introuvable.", HTTPStatus.NOT_FOUND)
            return
        try:
            data = candidate.read_bytes()
        except OSError:
            self._send_error_json("Photo illisible.", HTTPStatus.NOT_FOUND)
            return
        suffix = candidate.suffix.lower()
        content_type = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
            ".gif": "image/gif",
            ".bmp": "image/bmp",
        }.get(suffix, "application/octet-stream")
        self._send_bytes(data, content_type, cache="public, max-age=31536000, immutable")

    def _serve_art(self, rest: str) -> None:
        bits = rest.split("/")
        if len(bits) != 2:
            self._send_error_json("Jaquette invalide.", HTTPStatus.NOT_FOUND)
            return
        steam_id, kind = bits[0], bits[1]
        if steam_id not in STATE.steam_ids():
            self._send_error_json("Jaquette invalide.", HTTPStatus.NOT_FOUND)
            return
        art = get_art(steam_id, kind)
        if not art:
            self._send_error_json("Jaquette indisponible.", HTTPStatus.NOT_FOUND)
            return
        try:
            data = art.read_bytes()
        except OSError:
            self._send_error_json("Jaquette illisible.", HTTPStatus.NOT_FOUND)
            return
        self._send_bytes(data, "image/jpeg", cache="public, max-age=604800")


class OmniHTTPServer(ThreadingHTTPServer):
    daemon_threads = True


# --------------------------------------------------------------------------- #
#  Fenêtre Chrome, arrêt, watchdog
# --------------------------------------------------------------------------- #

def screen_size() -> tuple[int, int]:
    try:
        user32 = ctypes.windll.user32
        width = int(user32.GetSystemMetrics(0))
        height = int(user32.GetSystemMetrics(1))
        if width > 0 and height > 0:
            return width, height
    except Exception:
        pass
    return 1920, 1080


def open_web_window(url: str, browser: bool = False) -> None:
    """Ouvre un site dans Chrome avec le profil web dédié (sessions persistantes)."""
    chrome = detect_chrome()
    if not chrome:
        log.info("Chrome introuvable — ouverture du site dans le navigateur par défaut")
        webbrowser.open(url)
        return

    screen_w, screen_h = screen_size()
    if browser:
        width = min(1460, max(980, int(screen_w * 0.84)))
        height = min(940, max(680, int(screen_h * 0.86)))
    else:
        width = min(1380, max(920, int(screen_w * 0.76)))
        height = min(900, max(660, int(screen_h * 0.82)))
    left = max(0, (screen_w - width) // 2)
    top = max(0, (screen_h - height) // 2 - 12)

    args = [
        str(chrome),
        "--user-data-dir=" + str(WEB_PROFILE_DIR),
        "--window-size=" + f"{width},{height}",
        "--window-position=" + f"{left},{top}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-search-engine-choice-screen",
        "--disable-background-mode",
        "--hide-crash-restore-bubble",
        "--disable-features=Translate",
        "--disable-sync",
    ]
    if browser:
        args.append("--new-window")
        args.append(url)
    else:
        args.append("--app=" + url)

    try:
        subprocess.Popen(args, close_fds=True)
        log.info("Site web ouvert : %s (%s)", url, "navigateur" if browser else "service")
    except Exception as exc:
        log.warning("Chrome n'a pas démarré (%s) — navigateur par défaut", exc)
        try:
            webbrowser.open(url)
        except Exception:
            pass


def open_window(url: str) -> None:
    global CHROME_PROC
    chrome = detect_chrome()
    if not chrome:
        log.info("Chrome introuvable — ouverture dans le navigateur par défaut")
        webbrowser.open(url)
        return
    screen_w, screen_h = screen_size()
    width = min(1520, max(900, screen_w - 140))
    height = min(960, max(650, screen_h - 150))
    left = max(0, (screen_w - width) // 2)
    top = max(0, (screen_h - height) // 2 - 20)
    args = [
        str(chrome),
        "--app=" + url,
        "--user-data-dir=" + str(PROFILE_DIR),
        "--window-size=" + f"{width},{height}",
        "--window-position=" + f"{left},{top}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-search-engine-choice-screen",
        "--disable-background-mode",
        "--hide-crash-restore-bubble",
        "--disable-sync",
        "--disable-features=Translate,MediaRouter",
    ]
    try:
        CHROME_PROC = subprocess.Popen(args, close_fds=True)
        log.info("Fenêtre OMNI ouverte (Chrome PID %s)", CHROME_PROC.pid)
    except Exception as exc:
        log.warning("Chrome n'a pas démarré (%s) — navigateur par défaut", exc)
        try:
            webbrowser.open(url)
        except Exception:
            pass


def is_omni_instance(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1.5) as response:
            data = json.loads(response.read().decode("utf-8"))
            return data.get("app") == "omni"
    except Exception:
        return False


def request_shutdown(kill_chrome: bool = False) -> None:
    global CHROME_PROC
    if SHUTDOWN_EVENT.is_set():
        return
    SHUTDOWN_EVENT.set()
    if kill_chrome and CHROME_PROC is not None:
        try:
            subprocess.run(
                ["taskkill", "/PID", str(CHROME_PROC.pid), "/T", "/F"],
                capture_output=True,
                timeout=10,
                creationflags=CREATE_NO_WINDOW,
            )
        except Exception:
            pass
        CHROME_PROC = None
    if SERVER is not None:
        try:
            SERVER.shutdown()
        except Exception:
            pass


def watchdog() -> None:
    while not SHUTDOWN_EVENT.wait(3):
        now = time.time()
        if CHROME_PROC is not None:
            try:
                exited = CHROME_PROC.poll() is not None
            except Exception:
                exited = False
            if exited and now - LAST_PING > 20:
                log.info("Fenêtre OMNI fermée — arrêt du serveur")
                request_shutdown()
                return
        if PING_SEEN and now - LAST_PING > 150:
            log.info("Plus aucun signal de l'interface — arrêt du serveur")
            request_shutdown()
            return
        if not PING_SEEN and now - STARTED_AT > 120:
            log.info("Aucune interface connectée — arrêt du serveur")
            request_shutdown()
            return


def choose_server(preferred_port: int) -> tuple[OmniHTTPServer | None, int, bool]:
    for port in range(preferred_port, preferred_port + 10):
        if is_omni_instance(port):
            return None, port, True
        try:
            server = OmniHTTPServer(("127.0.0.1", port), OmniHandler)
            return server, port, False
        except OSError:
            continue
    return None, preferred_port, False


def main() -> int:
    parser = argparse.ArgumentParser(description="OMNI — lanceur de jeux et applications")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="port local (défaut : 7420)")
    parser.add_argument("--no-browser", action="store_true", help="ne pas ouvrir la fenêtre Chrome")
    parser.add_argument("--no-watchdog", action="store_true", help="désactiver l'arrêt automatique")
    parser.add_argument("--debug", action="store_true", help="journal détaillé")
    args = parser.parse_args()

    global SERVER, PORT, WATCHDOG_ENABLED, STARTED_AT
    setup_logging(args.debug)
    WATCHDOG_ENABLED = not args.no_watchdog
    log.info("OMNI %s démarre…", VERSION)

    server, port, already_running = choose_server(args.port)
    if already_running:
        url = f"http://127.0.0.1:{port}/"
        log.info("OMNI tourne déjà sur le port %d", port)
        if not args.no_browser:
            open_window(url)
        return 0
    if server is None:
        message = "Impossible de trouver un port local libre entre {} et {}.".format(
            args.port, args.port + 9
        )
        show_error("OMNI", message)
        return 1

    SERVER = server
    PORT = port
    url = f"http://127.0.0.1:{port}/"

    try:
        STATE.refresh()
    except Exception:
        log.exception("Erreur pendant la détection initiale")

    serve_thread = threading.Thread(target=server.serve_forever, name="omni-http", daemon=True)
    serve_thread.start()
    start_social_worker()
    log.info("Interface disponible sur %s", url)

    STARTED_AT = time.time()
    if WATCHDOG_ENABLED:
        threading.Thread(target=watchdog, name="omni-watchdog", daemon=True).start()

    if not args.no_browser:
        threading.Timer(0.35, lambda: open_window(url)).start()

    try:
        while not SHUTDOWN_EVENT.wait(0.6):
            pass
    except KeyboardInterrupt:
        request_shutdown()
    finally:
        try:
            server.server_close()
        except Exception:
            pass
        log.info("OMNI arrêté.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:
        show_error("OMNI", f"Erreur fatale : {exc}")
        raise

