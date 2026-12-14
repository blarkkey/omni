# Service social OMNI — Cloudflare Workers + D1

Ce dossier contient le petit serveur central qui alimente les fonctions
sociales d'OMNI :

- nombre total de membres et de personnes en ligne ;
- demandes d'ami et liste d'amis, indexées sur l'identité Discord ;
- présence : jeu lancé et musique écoutée, visible uniquement par tes amis et
  uniquement pendant que tu es en ligne.

Il tourne sur **Cloudflare Workers** avec une base **D1**. Le plan gratuit
suffit largement pour un lancement : 100 000 requêtes par jour, 5 millions de
lignes lues et 100 000 lignes écrites par jour. Aucun serveur à louer, aucune
carte bancaire, pas de mise en veille.

## Prérequis

- Un compte Cloudflare gratuit : <https://dash.cloudflare.com/sign-up>.
- Node.js 20 ou plus (déjà installé sur cette machine : Node 24).
- Un terminal PowerShell ouvert dans ce dossier.

## Déploiement automatique

```powershell
cd social-worker
powershell -ExecutionPolicy Bypass -File .\deploy.ps1
```

Le script :

1. ouvre la page de connexion Cloudflare si nécessaire (`npx wrangler login`) ;
2. crée la base D1 `omni-social` en Europe occidentale, ou la réutilise ;
3. applique `schema.sql` sur la base distante ;
4. déploie le Worker ;
5. affiche l'adresse publique du type
   `https://omni-social.ton-sous-domaine.workers.dev`.

**Copie cette adresse** : elle doit être inscrite dans `SOCIAL_DEFAULT_URL`
(`app.py`) avant de construire l'installateur 1.5.0. Elle peut aussi être
renseignée dans OMNI, page **Amis → Configurer le service**, sans reconstruire
l'application.

> La première fois, Cloudflare peut demander de choisir un sous-domaine
> `workers.dev`. Ouvre alors le tableau de bord Cloudflare → **Workers &
> Pages**, choisis un sous-domaine, puis relance le script.

## Déploiement manuel

```powershell
npx wrangler login
npx wrangler d1 create omni-social --location weur
```

Recopie le `database_id` affiché dans `wrangler.toml`, à la place de
`REMPLACER_PAR_L_ID`, puis :

```powershell
npx wrangler d1 execute omni-social --remote --file=schema.sql
npx wrangler deploy
```

Pour mettre à jour le service plus tard :

```powershell
npx wrangler deploy
```

## Tester en local

```powershell
npm install
npx wrangler d1 execute omni-social --local --file=schema.sql
npx wrangler dev --local --port 7450 --var OMNI_SOCIAL_DEV_FAKE:1
```

`OMNI_SOCIAL_DEV_FAKE=1` remplace la vérification Discord par des identités
simulées : **ne l'active jamais en production**. Sans cette variable, le
Worker vérifie chaque jeton auprès de `https://discord.com/api/v10/users/@me`.

Vérification rapide :

```powershell
Invoke-RestMethod http://127.0.0.1:7450/v1/health
```

La réponse contient `ok`, `name`, `version` et `stats` (`users`, `online`,
`window`).

## API

| Méthode | Route | Rôle |
| --- | --- | --- |
| `GET` | `/v1/health` | état du service et statistiques publiques |
| `GET` | `/v1/stats` | nombre de membres et de personnes en ligne |
| `POST` | `/v1/auth/discord` | vérifie un jeton Discord et renvoie un jeton OMNI |
| `GET` | `/v1/me` | profil et statistiques personnelles |
| `POST` | `/v1/presence` | met à jour le jeu, la musique et la dernière activité |
| `GET` | `/v1/friends` | amis, demandes reçues et envoyées |
| `POST` | `/v1/friends/request` | ajoute un ami par pseudo Discord |
| `POST` | `/v1/friends/respond` | accepte ou refuse une demande |
| `POST` | `/v1/friends/remove` | retire un ami |
| `POST` | `/v1/account/delete` | supprime le compte et ses amis |

Les routes protégées attendent `Authorization: Bearer <jeton OMNI>`. Le jeton
Discord n'est utilisé qu'une fois, à la connexion, et n'est jamais stocké par
le service.

## Données et confidentialité

La base D1 contient :

- l'identifiant Discord, le pseudo, le nom affiché et l'adresse de l'avatar ;
- le jeu lancé et la musique écoutée, avec l'horodatage de la dernière
  activité ;
- les liens d'amitié et les demandes en attente ;
- les jetons de session OMNI, stockés **hachés en SHA-256**, jamais en clair.

La présence n'est renvoyée qu'aux amis et seulement si la personne a été vue
dans les 120 dernières secondes. Un ami hors ligne apparaît « Hors ligne »,
sans jeu ni musique. La suppression du compte (`/v1/account/delete`) efface le
profil, les sessions et les amitiés.

Aucune donnée n'est revendue ni utilisée pour de la publicité.

## Limites et sécurité

- Limitation de débit en mémoire par isolate : 12 connexions Discord par
  10 minutes et 40 actions par heure et par adresse IP.
- Cloudflare filtre en amont les attaques volumétriques.
- Les requêtes SQL utilisent des paramètres liés (aucune concaténation de
  valeurs).
- Le corps des requêtes est limité à 64 Ko.
- CORS est ouvert (`*`) car l'API est publique et protégée par jeton ; les
  jetons ne sont jamais placés dans une URL.

## Supprimer le service

```powershell
npx wrangler delete
npx wrangler d1 delete omni-social
```

La suppression de la base efface définitivement les comptes, amitiés et
sessions.
