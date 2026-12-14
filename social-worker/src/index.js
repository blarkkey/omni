// Service social central d'OMNI — Cloudflare Worker + D1.
//
// Le code reprend l'API du service local (social/server.py) :
//   GET  /v1/health, /v1/stats, /v1/me, /v1/friends
//   POST /v1/auth/discord, /v1/presence,
//        /v1/friends/request, /v1/friends/respond, /v1/friends/remove,
//        /v1/account/delete
//
// Aucun secret n'est nécessaire : le client transmet son jeton Discord, le
// service vérifie /users/@me puis émet son propre jeton opaque.

const VERSION = "1.0.0";
const DISCORD_API = "https://discord.com/api/v10";
const ONLINE_WINDOW = 120;
const TOKEN_TTL = 180 * 24 * 3600;
const BODY_LIMIT = 64 * 1024;
const MAX_FRIENDS = 500;
const MAX_FRIEND_REQUESTS_PER_HOUR = 40;

const CORS = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "GET, POST, OPTIONS",
  "access-control-allow-headers": "Authorization, Content-Type",
  "access-control-max-age": "86400",
};

const now = () => Math.floor(Date.now() / 1000);

class HttpError extends Error {
  constructor(message, status = 400) {
    super(message);
    this.status = status;
  }
}

function json(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      ...CORS,
    },
  });
}

function fail(message, status = 400) {
  return json({ ok: false, error: message }, status);
}

async function sha256Hex(text) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function randomToken() {
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);
  const raw = btoa(String.fromCharCode(...bytes));
  return raw.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function clientIp(request) {
  const cf = request.headers.get("cf-connecting-ip");
  if (cf) return cf.trim().slice(0, 64);
  const forwarded = request.headers.get("x-forwarded-for");
  if (forwarded) return forwarded.split(",")[0].trim().slice(0, 64);
  return "inconnu";
}

async function readJson(request) {
  const declared = Number(request.headers.get("content-length") || 0);
  if (declared > BODY_LIMIT) throw new HttpError("Contenu trop volumineux.");
  const text = await request.text();
  if (text.length > BODY_LIMIT) throw new HttpError("Contenu trop volumineux.");
  if (!text) return {};
  let payload;
  try {
    payload = JSON.parse(text);
  } catch {
    throw new HttpError("Contenu JSON invalide.");
  }
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    throw new HttpError("Contenu JSON invalide.");
  }
  return payload;
}

// ---------------------------------------------------------------------------
//  Limitation de débit (par isolate ; Cloudflare filtre déjà les abus massifs)
// ---------------------------------------------------------------------------

function limiter(limit, window) {
  return { limit, window, hits: new Map() };
}

const AUTH_LIMIT = limiter(12, 600);
const REQUEST_LIMIT = limiter(MAX_FRIEND_REQUESTS_PER_HOUR, 3600);
const PRESENCE_LIMIT = limiter(600, 3600);

function allow(limiter, key) {
  const stamp = Date.now() / 1000;
  if (limiter.hits.size > 5000) {
    for (const [item, stamps] of limiter.hits) {
      const kept = stamps.filter((value) => value > stamp - limiter.window);
      if (kept.length) limiter.hits.set(item, kept);
      else limiter.hits.delete(item);
    }
  }
  const stamps = (limiter.hits.get(key) || []).filter((value) => value > stamp - limiter.window);
  if (stamps.length >= limiter.limit) {
    limiter.hits.set(key, stamps);
    return false;
  }
  stamps.push(stamp);
  limiter.hits.set(key, stamps);
  return true;
}

// ---------------------------------------------------------------------------
//  Accès D1
// ---------------------------------------------------------------------------

async function first(env, sql, args = []) {
  return env.DB.prepare(sql).bind(...args).first();
}

async function all(env, sql, args = []) {
  const result = await env.DB.prepare(sql).bind(...args).all();
  return result.results || [];
}

async function userByToken(env, token) {
  if (!token) return null;
  const tokenHash = await sha256Hex(token);
  return first(
    env,
    "SELECT users.* FROM sessions JOIN users ON users.id = sessions.user_id"
      + " WHERE sessions.token_hash = ? AND sessions.expires_at >= ?",
    [tokenHash, now()],
  );
}

async function userById(env, userId) {
  return first(env, "SELECT * FROM users WHERE id = ?", [userId]);
}

async function stats(env) {
  const total = await first(env, "SELECT COUNT(*) AS count FROM users");
  const online = await first(
    env,
    "SELECT COUNT(*) AS count FROM users WHERE last_seen >= ?",
    [now() - ONLINE_WINDOW],
  );
  return {
    users: Number(total?.count || 0),
    online: Number(online?.count || 0),
    window: ONLINE_WINDOW,
  };
}

async function upsertUser(env, profile) {
  const stamp = now();
  const userId = String(profile.id);
  const username = String(profile.username || "utilisateur").slice(0, 64);
  const displayName = String(profile.global_name || username).slice(0, 64);
  const avatar = String(profile.avatar_url || "").slice(0, 300);
  const token = randomToken();
  const tokenHash = await sha256Hex(token);
  const tokenExpires = stamp + TOKEN_TTL;

  const existing = await userById(env, userId);
  const statements = [];
  if (!existing) {
    const baseKey = username.normalize("NFKC").toLowerCase();
    let key = baseKey;
    let suffix = 1;
    while (await first(env, "SELECT 1 AS found FROM users WHERE username_key = ? AND id <> ?", [key, userId])) {
      key = suffix === 1 ? `${baseKey}#${userId.slice(-4)}` : `${baseKey}#${suffix}`;
      suffix += 1;
    }
    statements.push(
      env.DB.prepare(
        "INSERT INTO users (id, username, username_key, display_name, avatar,"
          + " created_at, last_seen) VALUES (?, ?, ?, ?, ?, ?, ?)",
      ).bind(userId, username, key, displayName, avatar, stamp, stamp),
    );
  } else {
    statements.push(
      env.DB.prepare(
        "UPDATE users SET username = ?, display_name = ?, avatar = ?, last_seen = ?"
          + " WHERE id = ?",
      ).bind(username, displayName, avatar, stamp, userId),
    );
  }
  statements.push(env.DB.prepare("DELETE FROM sessions WHERE expires_at < ?").bind(stamp));
  statements.push(
    env.DB.prepare(
      "INSERT OR REPLACE INTO sessions (token_hash, user_id, created_at, expires_at)"
        + " VALUES (?, ?, ?, ?)",
    ).bind(tokenHash, userId, stamp, tokenExpires),
  );
  await env.DB.batch(statements);
  return { row: await userById(env, userId), token };
}

async function setPresence(env, userId, game, music) {
  const stamp = now();
  const gameName = String(game?.name || "").slice(0, 80);
  let gameStarted = 0;
  if (game?.started != null) {
    const parsed = Number(game.started);
    gameStarted = Number.isFinite(parsed) ? Math.trunc(parsed) : 0;
  }
  const musicTitle = String(music?.title || "").slice(0, 120);
  const musicArtist = String(music?.artist || "").slice(0, 120);
  const musicSource = String(music?.source || "").slice(0, 40);
  await env.DB.prepare(
    "UPDATE users SET last_seen = ?, presence_at = ?, game_name = ?,"
      + " game_started = ?, music_title = ?, music_artist = ?, music_source = ?"
      + " WHERE id = ?",
  ).bind(stamp, stamp, gameName, gameStarted, musicTitle, musicArtist, musicSource, userId).run();
}

async function usersByIds(env, ids) {
  if (!ids.length) return new Map();
  const unique = [...new Set(ids)];
  const placeholders = unique.map(() => "?").join(",");
  const rows = await all(env, `SELECT * FROM users WHERE id IN (${placeholders})`, unique);
  return new Map(rows.map((row) => [String(row.id), row]));
}

async function friendRows(env, userId) {
  return all(env, "SELECT * FROM friendships WHERE user_a = ? OR user_b = ?", [userId, userId]);
}

async function friendRequest(env, userId, targetId) {
  if (userId === targetId) return "self";
  const [a, b] = [userId, targetId].sort();
  const stamp = now();
  const row = await first(env, "SELECT * FROM friendships WHERE user_a = ? AND user_b = ?", [a, b]);
  if (row) {
    if (row.status === "accepted") return "already";
    if (Number(row.created_at || 0) && row.requested_by === userId) return "pending";
    await env.DB.prepare(
      "UPDATE friendships SET status = 'accepted', updated_at = ? WHERE user_a = ? AND user_b = ?",
    ).bind(stamp, a, b).run();
    return "accepted";
  }
  const count = await first(
    env,
    "SELECT COUNT(*) AS count FROM friendships WHERE status = 'accepted'"
      + " AND (user_a = ? OR user_b = ?)",
    [userId, userId],
  );
  if (Number(count?.count || 0) >= MAX_FRIENDS) return "full";
  await env.DB.prepare(
    "INSERT INTO friendships (user_a, user_b, status, requested_by, created_at, updated_at)"
      + " VALUES (?, ?, 'pending', ?, ?, ?)",
  ).bind(a, b, userId, stamp, stamp).run();
  return "sent";
}

async function respond(env, userId, otherId, accept) {
  const [a, b] = [userId, otherId].sort();
  const row = await first(env, "SELECT * FROM friendships WHERE user_a = ? AND user_b = ?", [a, b]);
  if (!row || row.status !== "pending" || row.requested_by === userId) return false;
  if (accept) {
    await env.DB.prepare(
      "UPDATE friendships SET status = 'accepted', updated_at = ? WHERE user_a = ? AND user_b = ?",
    ).bind(now(), a, b).run();
  } else {
    await env.DB.prepare("DELETE FROM friendships WHERE user_a = ? AND user_b = ?", [a, b]).run();
  }
  return true;
}

async function remove(env, userId, otherId) {
  const [a, b] = [userId, otherId].sort();
  const result = await env.DB.prepare(
    "DELETE FROM friendships WHERE user_a = ? AND user_b = ?",
  ).bind(a, b).run();
  return Number(result.meta?.changes || 0) > 0;
}

async function deleteUser(env, userId) {
  await env.DB.batch([
    env.DB.prepare("DELETE FROM friendships WHERE user_a = ? OR user_b = ?").bind(userId, userId),
    env.DB.prepare("DELETE FROM sessions WHERE user_id = ?").bind(userId),
    env.DB.prepare("DELETE FROM users WHERE id = ?").bind(userId),
  ]);
}

// ---------------------------------------------------------------------------
//  Vues
// ---------------------------------------------------------------------------

function userPublic(row, includePresence) {
  const online = Number(row.last_seen || 0) >= now() - ONLINE_WINDOW;
  const payload = {
    id: String(row.id),
    username: String(row.username),
    displayName: String(row.display_name || row.username),
    avatar: String(row.avatar || ""),
    online,
    lastSeen: Number(row.last_seen || 0),
    createdAt: Number(row.created_at || 0),
  };
  if (includePresence && online) {
    payload.game = row.game_name
      ? { name: String(row.game_name), started: Number(row.game_started || 0) }
      : null;
    payload.music = row.music_title
      ? {
          title: String(row.music_title),
          artist: String(row.music_artist || ""),
          source: String(row.music_source || ""),
        }
      : null;
  } else {
    payload.game = null;
    payload.music = null;
  }
  return payload;
}

async function statsFor(env, user) {
  const base = await stats(env);
  const rows = await friendRows(env, String(user.id));
  base.friends = rows.filter((row) => row.status === "accepted").length;
  base.incoming = rows.filter(
    (row) => row.status === "pending" && row.requested_by !== String(user.id),
  ).length;
  return base;
}

async function friendsPayload(env, user) {
  const userId = String(user.id);
  const rows = await friendRows(env, userId);
  const acceptedIds = [];
  const incoming = [];
  const outgoing = [];
  for (const row of rows) {
    const otherId = String(row.user_a === userId ? row.user_b : row.user_a);
    if (row.status === "accepted") {
      acceptedIds.push(otherId);
    } else if (row.requested_by === userId) {
      outgoing.push({ id: otherId, since: Number(row.created_at || 0) });
    } else {
      incoming.push({ id: otherId, since: Number(row.created_at || 0) });
    }
  }
  const people = await usersByIds(env, [
    ...acceptedIds,
    ...incoming.map((item) => item.id),
    ...outgoing.map((item) => item.id),
  ]);

  const friends = acceptedIds
    .map((id) => people.get(id))
    .filter(Boolean)
    .map((row) => userPublic(row, true));
  friends.sort((a, b) => (a.online === b.online ? b.lastSeen - a.lastSeen : a.online ? -1 : 1));

  const brief = (entry) => {
    const row = people.get(entry.id);
    return row ? { ...userPublic(row, false), since: entry.since } : null;
  };

  return {
    me: userPublic(user, true),
    friends,
    incoming: incoming.map(brief).filter(Boolean),
    outgoing: outgoing.map(brief).filter(Boolean),
    stats: await statsFor(env, user),
    serverTime: now(),
    onlineWindow: ONLINE_WINDOW,
  };
}

// ---------------------------------------------------------------------------
//  Discord
// ---------------------------------------------------------------------------

function fakeProfile(token) {
  const safe = token.replace(/[^a-zA-Z0-9]/g, "").slice(0, 16) || "test";
  const hash = [...safe].reduce((value, char) => (value * 31 + char.charCodeAt(0)) >>> 0, 7);
  return {
    id: "9".repeat(15) + String(hash % 1000).padStart(3, "0"),
    username: safe,
    global_name: safe.charAt(0).toUpperCase() + safe.slice(1),
    avatar_url: "",
  };
}

async function discordProfile(env, token) {
  if (String(env.OMNI_SOCIAL_DEV_FAKE || "") === "1") {
    console.warn("MODE TEST : identité Discord simulée");
    return fakeProfile(token);
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 12000);
  let response;
  try {
    response = await fetch(`${DISCORD_API}/users/@me`, {
      headers: { Authorization: `Bearer ${token}`, Accept: "application/json" },
      signal: controller.signal,
    });
  } catch {
    throw new HttpError("Discord est injoignable pour le moment.", 401);
  } finally {
    clearTimeout(timer);
  }
  if (response.status === 401 || response.status === 403) {
    throw new HttpError("Jeton Discord invalide ou expiré.", 401);
  }
  if (!response.ok) {
    throw new HttpError(`Discord a répondu ${response.status}.`, 401);
  }
  let payload;
  try {
    payload = await response.json();
  } catch {
    throw new HttpError("Réponse Discord inattendue.", 401);
  }
  if (!payload || !/^\d+$/.test(String(payload.id || ""))) {
    throw new HttpError("Réponse Discord inattendue.", 401);
  }
  const avatarHash = String(payload.avatar || "");
  let avatarUrl = "";
  if (avatarHash) {
    const suffix = avatarHash.startsWith("a_") ? "gif" : "png";
    avatarUrl = `https://cdn.discordapp.com/avatars/${payload.id}/${avatarHash}.${suffix}?size=128`;
  }
  return {
    id: String(payload.id),
    username: String(payload.username || "utilisateur"),
    global_name: String(payload.global_name || ""),
    avatar_url: avatarUrl,
  };
}

// ---------------------------------------------------------------------------
//  Routes
// ---------------------------------------------------------------------------

async function currentUser(env, request) {
  const header = request.headers.get("authorization") || "";
  const token = header.toLowerCase().startsWith("bearer ") ? header.slice(7).trim() : "";
  return userByToken(env, token);
}

async function authDiscord(env, request) {
  if (!allow(AUTH_LIMIT, clientIp(request))) {
    return fail("Trop de tentatives. Réessaie dans quelques minutes.", 429);
  }
  const body = await readJson(request);
  const token = String(body.token || "").trim();
  if (!token || token.length > 400) return fail("Jeton Discord manquant.");
  const profile = await discordProfile(env, token);
  const { row, token: session } = await upsertUser(env, profile);
  return json({
    ok: true,
    token: session,
    expiresAt: now() + TOKEN_TTL,
    user: userPublic(row, true),
    stats: await stats(env),
  });
}

async function handleGet(env, request, path) {
  if (path === "/" || path === "/v1/health") {
    return json({ ok: true, name: "OMNI Social", version: VERSION, stats: await stats(env) });
  }
  if (path === "/v1/stats") {
    return json({ ok: true, ...(await stats(env)) });
  }
  const user = await currentUser(env, request);
  if (!user) return fail("Session OMNI expirée.", 401);
  if (path === "/v1/me") {
    return json({ ok: true, user: userPublic(user, true), stats: await statsFor(env, user) });
  }
  if (path === "/v1/friends") {
    return json({ ok: true, ...(await friendsPayload(env, user)) });
  }
  return fail("Route inconnue.", 404);
}

async function handlePost(env, request, path) {
  if (path === "/v1/auth/discord") return authDiscord(env, request);
  if (path === "/v1/presence") {
    if (!allow(PRESENCE_LIMIT, clientIp(request))) {
      return fail("Trop de mises à jour de présence. Réessaie dans quelques minutes.", 429);
    }
  } else if (!allow(REQUEST_LIMIT, clientIp(request))) {
    return fail("Trop de requêtes. Réessaie dans quelques minutes.", 429);
  }
  const user = await currentUser(env, request);
  if (!user) return fail("Session OMNI expirée. Reconnecte Discord.", 401);
  const userId = String(user.id);

  if (path === "/v1/presence") {
    const body = await readJson(request);
    const game = body.game;
    const music = body.music;
    if (game != null && (typeof game !== "object" || Array.isArray(game))) {
      throw new HttpError("Présence de jeu invalide.");
    }
    if (music != null && (typeof music !== "object" || Array.isArray(music))) {
      throw new HttpError("Présence musicale invalide.");
    }
    await setPresence(env, userId, game, music);
    const fresh = await userById(env, userId);
    return json({
      ok: true,
      user: fresh ? userPublic(fresh, true) : null,
      stats: await statsFor(env, user),
      ...(await friendsPayload(env, fresh || user)),
    });
  }

  if (path === "/v1/friends/request") {
    const body = await readJson(request);
    const handle = String(body.username || "").trim().replace(/^@+/, "");
    if (!handle) throw new HttpError("Indique un pseudo Discord.");
    const lowered = handle.normalize("NFKC").toLowerCase();
    const target = await first(
      env,
      "SELECT * FROM users WHERE id = ? OR username_key = ?",
      [handle, lowered],
    );
    if (!target) return fail("Aucun utilisateur OMNI ne correspond à ce pseudo.", 404);
    const result = await friendRequest(env, userId, String(target.id));
    const messages = {
      self: "Tu ne peux pas t'ajouter toi-même.",
      already: "Vous êtes déjà amis.",
      pending: "Une demande est déjà en attente.",
      full: "Ta liste d'amis est pleine.",
    };
    if (messages[result]) return fail(messages[result]);
    return json({
      ok: true,
      result,
      message:
        result === "accepted"
          ? "Demande acceptée : vous êtes amis."
          : `Demande envoyée à ${target.display_name || target.username}.`,
      ...(await friendsPayload(env, user)),
    });
  }

  if (path === "/v1/friends/respond") {
    const body = await readJson(request);
    const other = String(body.id || "");
    const accept = Boolean(body.accept);
    if (!other) throw new HttpError("Demande invalide.");
    if (!(await respond(env, userId, other, accept))) {
      return fail("Cette demande n'existe plus.", 404);
    }
    return json({
      ok: true,
      message: accept ? "Demande acceptée." : "Demande refusée.",
      ...(await friendsPayload(env, user)),
    });
  }

  if (path === "/v1/friends/remove") {
    const body = await readJson(request);
    const other = String(body.id || "");
    if (!other) throw new HttpError("Ami invalide.");
    if (!(await remove(env, userId, other))) {
      return fail("Cet ami n'est plus dans ta liste.", 404);
    }
    return json({
      ok: true,
      message: "Ami retiré.",
      ...(await friendsPayload(env, user)),
    });
  }

  if (path === "/v1/account/delete") {
    await deleteUser(env, userId);
    return json({ ok: true });
  }

  return fail("Route inconnue.", 404);
}

export default {
  async fetch(request, env) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS });
    }
    const path = new URL(request.url).pathname.replace(/\/+$/, "") || "/";
    try {
      if (request.method === "GET") {
        return await handleGet(env, request, path);
      }
      if (request.method === "POST") {
        return await handlePost(env, request, path);
      }
      return fail("Méthode non autorisée.", 405);
    } catch (error) {
      if (error instanceof HttpError) {
        return fail(error.message, error.status);
      }
      console.error("Erreur du service social", path, error);
      return fail("Erreur interne du service social.", 500);
    }
  },
};
