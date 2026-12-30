# OMNI 1.5.1

OMNI est un lanceur local pour Windows : jeux, applications, streaming,
navigation et communauté dans une seule interface sombre, en français.

Cette mise à jour corrective fait reconnaître le **nouveau lanceur Epic Games**
(eglv2) et les jeux qu'il installe, tout en conservant les favoris et les
réglages existants.

## Corrections

- **Nouveau lanceur Epic Games reconnu** : OMNI détecte le lanceur installé
  dans `%LOCALAPPDATA%\Epic Games\Launcher\EpicGamesLauncher.exe`. Si
  l'exécutable n'est pas à cet endroit, l'association de protocole Windows
  `com.epicgames.launcher://` sert de repli.
- **Jeux du nouveau lanceur** : OMNI lit désormais
  `%LOCALAPPDATA%\com.epicgames.eglv2\installations.jsonl` et les titres de la
  bibliothèque Epic (`library-cache.json`). Les installations incomplètes sont
  ignorées et une mise à jour en cours conserve la dernière version complète.
- **Ancien lanceur toujours pris en charge** : les anciens emplacements
  d'`EpicGamesLauncher.exe` et les manifestes
  `C:\ProgramData\Epic\EpicGamesLauncher\Data\Manifests` restent détectés.
- **Favoris et icônes conservés** : les identifiants existants
  (`epic_fortnite`, `epic_sugar`) sont réutilisés et les icônes sont extraites
  des exécutables du nouveau lanceur.
- **Lancement des jeux** : les jeux s'ouvrent via le lien officiel
  `com.epicgames.launcher://apps/...` géré par le lanceur Epic Games.

## Fonctionnalités principales

- Connexion Discord obligatoire à la première ouverture, compteur de membres,
  amis et présence en direct (jeu lancé et musique écoutée).
- Détection automatique des jeux et applications : Steam, Epic Games (nouveau
  et ancien lanceurs), Riot Games, Roblox / Bloxstrap, EA app, Spotify,
  Apple Music et Google Chrome.
- Bibliothèque avec jaquettes, recherche, filtres, favoris et masquage.
- Divertissement et navigateur avec sessions persistantes, thèmes personnalisés
  et fonds photo animés.

## Confidentialité

- Le serveur local d'OMNI n'écoute que sur `127.0.0.1`.
- La connexion Discord est obligatoire et lit uniquement le profil public et
  les comptes liés. Les jetons Discord sont chiffrés localement avec Windows
  DPAPI dans `cache/accounts.dat`.
- La présence (jeu et musique) n'est visible que par tes amis OMNI et seulement
  quand tu es en ligne. L'interrupteur **Partager ma présence** la masque
  immédiatement.
- Aucune télémétrie, aucune publicité, aucun message Discord lu ou stocké.
- OMNI ne voit jamais tes mots de passe Discord, Crunchyroll, ADN, Spotify ou
  YouTube.

## Installation

1. Télécharge **`OMNI-Setup-1.5.1.exe`** ci-dessous.
2. Double-clique sur le fichier.
3. Suis l'assistant, puis lance OMNI depuis le raccourci du Bureau ou du menu
   Démarrer.
4. Si c'est ta première installation, connecte ton compte Discord pour
   débloquer le lanceur.

L'installation ne demande pas de droits administrateur. Elle met à jour une
version précédente sans supprimer `config.json`, les favoris ni le profil Chrome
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

### Vérifier le fichier

SHA-256 de `OMNI-Setup-1.5.1.exe` :

```text
EED7C923F836EC45A9856A3B26A2BEE9E0F5296833FE8FB13E0E7093FC8999CD
```

Sous PowerShell :

```powershell
Get-FileHash .\OMNI-Setup-1.5.1.exe -Algorithm SHA256
```

La valeur doit être identique.

## Notes

- Si OMNI était déjà ouvert pendant la mise à jour, ferme-le puis relance-le
  pour charger la nouvelle détection Epic Games.
- Les services de streaming (YouTube, Crunchyroll, ADN, Spotify Web) utilisent
  toujours une fenêtre Chrome dédiée, car la lecture DRM l'exige. Le lanceur
  lui-même est natif.
- OMNI ne stocke jamais tes mots de passe. Les sessions sont conservées dans le
  profil Chrome local `cache/web-profile`.
- La présence de jeu ne fonctionne que pour les jeux lancés depuis OMNI. Un
  jeu démarré directement depuis le lanceur Epic Games n'est pas détecté.
- La désinstallation supprime `cache/` et `logs/` ; `config.json` est conservé.

## Désinstallation

Paramètres Windows → Applications → OMNI → Désinstaller, ou le raccourci
« Désinstaller OMNI » du menu Démarrer.

`config.json` est conservé pour retrouver tes favoris en cas de réinstallation.
Supprime le dossier `%LOCALAPPDATA%\Programs\OMNI` pour repartir de zéro.

## Fichiers

- `OMNI-Setup-1.5.1.exe` — installateur Windows (recommandé)
- `SHA256SUMS.txt` — empreinte du fichier
- `README.md` — documentation complète
- `DISCORD.md` — guide Discord, communauté et configuration avancée

Bon lancement !
