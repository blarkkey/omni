# OMNI 1.5.0

OMNI est un lanceur local pour Windows : jeux, applications, streaming,
navigation et communauté dans une seule interface sombre, en français.

Cette version fait de Discord ton identité OMNI et ajoute la **communauté** :
nombre de membres, amis, jeu lancé et musique écoutée. Les thèmes personnalisés,
les fonds photo animés et les sessions locales de la 1.4.0 restent disponibles.

## Nouveautés

- **Connexion Discord obligatoire** : à la première ouverture, un écran plein
  écran demande de connecter Discord. Le lanceur reste verrouillé tant que ce
  n'est pas fait. Une seule connexion par PC, via OAuth2 PKCE et l'application
  Discord publique intégrée.
- **Compteur de la communauté** : le nombre total de membres et de personnes
  en ligne s'affiche sur l'écran de connexion, dans la barre latérale et sur la
  page **Amis**.
- **Amis OMNI** : ajoute une personne avec son pseudo Discord, accepte ou
  refuse les demandes, retire un ami. Chaque carte affiche son avatar, son
  pseudo et sa présence.
- **Présence en direct** : OMNI détecte les jeux lançés depuis le lanceur et la
  musique jouée dans Windows via GSMTC (Spotify, Apple Music, lecteurs
  compatibles). Le jeu ou le morceau apparaît chez tes amis.
- **Vie privée maîtrisée** : la présence n'est visible que par tes amis et
  seulement quand tu es en ligne (activité dans les 120 dernières secondes).
  L'interrupteur **Partager ma présence** la masque immédiatement.
- **Service social robuste** : le service central tourne sur Cloudflare
  Workers + D1 (plan gratuit). S'il est momentanément injoignable, OMNI reste
  utilisable et un bandeau propose de réessayer.
- **Sessions protégées** : jeton Discord chiffré avec Windows DPAPI, session
  sociale chiffrée dans `cache/social.dat`, jetons de session hachés en
  SHA-256 côté serveur.

## Confidentialité

- Le serveur local d'OMNI n'écoute que sur `127.0.0.1`.
- La connexion Discord est obligatoire et lit uniquement ton profil public
  (`identify`) et tes comptes liés (`connections`).
- Le service social stocke ton identifiant Discord, ton pseudo, ton nom
  affiché, ton avatar, ton jeu, ta musique, tes horodatages de présence et tes
  amitiés. Ton jeton Discord n'y est pas conservé.
- Ton jeu et ta musique ne sont jamais publics : seuls tes amis les voient,
  et uniquement lorsque tu es en ligne.
- Aucune télémétrie, aucune publicité, aucun message Discord lu ou stocké.
- OMNI ne voit jamais tes mots de passe Discord, Crunchyroll, ADN, Spotify ou
  YouTube.

## Installation

1. Télécharge **`OMNI-Setup-1.5.0.exe`** ci-dessous.
2. Double-clique sur le fichier.
3. Suis l'assistant, puis lance OMNI depuis le raccourci du Bureau ou du menu
   Démarrer.
4. Connecte ton compte Discord pour débloquer le lanceur.

L'installation ne demande pas de droits administrateur. Elle met à jour une
version précédente sans supprimer `config.json` ni le profil Chrome
`cache/web-profile`.

L'installateur inclut le serveur autonome **`OMNI-Server.exe`** : Python n'est
pas nécessaire pour la version installée.

### Prérequis

- Windows 10 ou 11, 64 bits.
- Microsoft Edge WebView2, normalement déjà installé avec Edge. Si absent,
  l'installateur propose la page de téléchargement.
- Une connexion Internet pour la première connexion Discord et les fonctions
  sociales.

### Avertissement SmartScreen

L'exécutable n'est pas signé numériquement. Windows peut afficher un
avertissement SmartScreen. Clique sur **Informations complémentaires**, puis
sur **Exécuter quand même**.

### Connecter Discord

Aucune configuration n'est nécessaire pour la plupart des utilisateurs :

1. Au premier lancement, clique sur **Se connecter avec Discord**.
2. Autorise OMNI dans la page officielle Discord, puis reviens dans OMNI.
3. Le lanceur se débloque et ton profil OMNI est créé automatiquement.

L'application Discord publique d'OMNI est utilisée automatiquement. Les
utilisateurs avancés peuvent choisir leur propre application via **Comptes →
Utiliser une autre application**. Le guide complet est dans **`DISCORD.md`**,
également installé avec OMNI.

Discord ne fournit que le profil public et la liste des comptes liés. OMNI ne
reçoit jamais tes mots de passe.

### Vérifier le fichier

SHA-256 de `OMNI-Setup-1.5.0.exe` :

```text
F9D9935D50C98BE8A7EBF46D83D2360F0BD4BEDE993B149608C65CB3871C3A57
```

Sous PowerShell :

```powershell
Get-FileHash .\OMNI-Setup-1.5.0.exe -Algorithm SHA256
```

La valeur doit être identique.

## Épingler dans la barre des tâches

1. Lance OMNI.
2. Fais un clic droit sur l'icône OMNI dans la barre des tâches.
3. Choisis **Épingler à la barre des tâches**.

OMNI possède son propre identifiant d'application : il n'est pas regroupé avec
Chrome ni avec Python.

## Notes

- Les services de streaming (YouTube, Crunchyroll, ADN, Spotify Web) utilisent
  toujours une fenêtre Chrome dédiée, car la lecture DRM l'exige. Le lanceur
  lui-même est bien natif.
- OMNI ne stocke jamais tes mots de passe. Les sessions sont conservées dans
  le profil Chrome local `cache/web-profile`.
- La présence de jeu ne fonctionne que pour les jeux lancés depuis OMNI. Un
  jeu démarré directement depuis Steam n'est pas détecté.
- La musique dépend de la session multimédia Windows : certains lecteurs ou
  sites web ne la publient pas.
- Si le service social est indisponible, la connexion Discord débloque quand
  même OMNI ; les amis et le compteur reviennent dès que le service répond.
- La désinstallation supprime `cache/` et `logs/` ; `config.json` est conservé.

## Désinstallation

Paramètres Windows → Applications → OMNI → Désinstaller, ou le raccourci
« Désinstaller OMNI » du menu Démarrer.

`config.json` est conservé pour retrouver tes favoris en cas de réinstallation.
Supprime le dossier `%LOCALAPPDATA%\Programs\OMNI` pour repartir de zéro.

## Fichiers

- `OMNI-Setup-1.5.0.exe` — installateur Windows (recommandé)
- `SHA256SUMS.txt` — empreinte du fichier
- `DISCORD.md` — guide Discord, communauté et configuration avancée

Bon lancement !

