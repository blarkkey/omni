# OMNI

OMNI est un lanceur local pour Windows : tous tes jeux et applications dans une
seule interface sombre, en français, avec un accès direct à tes services de
streaming, un navigateur connecté et une communauté intégrée.

À la première ouverture, une **connexion Discord est obligatoire** : elle sert
d'identité OMNI et débloque le lanceur. Ensuite, tu retrouves le nombre de
membres, tes amis et ce qu'ils jouent ou écoutent, en direct.

La fenêtre OMNI est une **vraie application Windows** (WinForms + WebView2),
avec son icône, son nom et son identité dans la barre des tâches. Le serveur
qui alimente l'interface reste local et n'écoute que sur `127.0.0.1`. Les
fonctions sociales utilisent un petit service central hébergé séparément :
voir la section **Communauté OMNI**.

## Installation

1. Télécharge **`OMNI-Setup-1.5.1.exe`** depuis la page Releases du projet.
2. Double-clique sur le fichier.
3. Suis l'assistant. OMNI s'installe dans
   `%LOCALAPPDATA%\Programs\OMNI`, sans droits administrateur.
4. Lance OMNI depuis le raccourci du Bureau ou du menu Démarrer.
5. Connecte ton compte Discord : l'accès au lanceur se débloque après cette
   première connexion, une seule fois par PC.

L'installateur inclut le serveur autonome **`OMNI-Server.exe`** : Python n'est
pas nécessaire pour la version installée.

Prérequis :

- Windows 10 ou 11, 64 bits.
- Le runtime **Microsoft Edge WebView2**, normalement déjà présent avec Edge.
  S'il manque, l'installateur propose la page de téléchargement.

> L'exécutable n'est pas signé numériquement. Windows peut afficher un
> avertissement SmartScreen. Clique sur **Informations complémentaires**, puis
> sur **Exécuter quand même**.

## Fonctionnalités

- **Détection automatique** des jeux et applications installés : bibliothèques
  Steam, nouveau lanceur Epic Games (eglv2) et anciens manifestes Epic Games,
  Riot Games, Roblox / Bloxstrap, EA app, Spotify, Apple Music et Google Chrome.
- **Bibliothèque de jeux** avec jaquettes Steam, recherche instantanée,
  filtres par source, favoris et masquage.
- **Applications** : Steam, Epic Games, Riot Client, EA app, Spotify,
  Apple Music, Chrome, Discord et tes ajouts personnels.
- **Ajout manuel** de n'importe quel `.exe` (jeu ou application), avec
  arguments de lancement optionnels.
- **Divertissement** : YouTube, Crunchyroll, ADN et Spotify Web s'ouvrent avec
  ta session, dans une fenêtre Chrome dédiée.
- **Navigateur OMNI** : saisis une adresse, une vidéo ou une recherche ; Chrome
  s'ouvre avec un profil local persistant.
- **Mode tray** : la croix masque OMNI dans la zone de notification. Clic droit
  sur l'icône pour rouvrir ou quitter.
- **Démarrage avec Windows** : clic droit sur l'icône tray →
  « Lancer au démarrage de Windows ».
- **Mémoire de la fenêtre** : taille, position et état maximisé sont conservés.
- **Instance unique** : relancer OMNI réactive la fenêtre déjà ouverte.
- **Thèmes personnalisés** : choisis deux couleurs, applique-les et enregistre
  jusqu'à 20 thèmes nommés pour les retrouver en un clic.
- **Fonds photo animés** : ajoute jusqu'à 16 photos, affiche-les en fond fixe ou
  en diaporama, avec mouvement lent, voile réglable et rythme personnalisable.
- **Connexion Discord obligatoire** : une seule fois à la première ouverture,
  avec OAuth2 PKCE et l'application Discord publique intégrée. Ton profil et
  tes comptes liés (Crunchyroll, Spotify, YouTube, Steam…) apparaissent dans un
  hub dédié.
- **Communauté OMNI** : nombre total de membres et de personnes en ligne,
  demandes d'ami par pseudo Discord, liste d'amis et présence en direct.
- **Présence jeu et musique** : OMNI détecte les jeux lancés depuis le lanceur
  et la musique jouée dans Windows (Spotify, Apple Music, lecteur compatible).
  Seuls tes amis voient ces informations, et seulement quand tu es en ligne.
- **Partage contrôlé** : un interrupteur dans **Amis** coupe instantanément le
  partage de ta présence, sans te déconnecter.
- **Sessions locales** : Crunchyroll, ADN, Spotify et YouTube gardent leur
  session dans le profil Chrome d'OMNI, sans ressaisie à chaque lancement.
- **Personnalisation** : quatre accents prêts à l'emploi, icônes extraites des
  exécutables, raccourci sur le Bureau et dans le menu Démarrer.

## Épingler dans la barre des tâches

1. Lance **OMNI** avec le raccourci du Bureau ou du menu Démarrer.
2. Fais un clic droit sur l'icône **OMNI** dans la barre des tâches.
3. Choisis **Épingler à la barre des tâches**.

La fenêtre appartient à `OMNI.exe` et utilise son propre identifiant
d'application : elle n'est plus regroupée avec Chrome ni avec Python.

## Thèmes et fonds photo

Ouvre **Paramètres** pour personnaliser l'ambiance :

- **Thème personnalisé** : choisis une couleur principale et une couleur
  secondaire, clique sur **Appliquer** pour les voir tout de suite, puis donne
  un nom et clique sur **Enregistrer**. Tes thèmes sont conservés et
  réutilisables en un clic, jusqu'à 20.
- **Fond photo animé** : clique sur **Ajouter des photos** et sélectionne
  plusieurs images (JPG, PNG, WEBP, GIF ou BMP, 50 Mo max par photo). OMNI les
  copie dans son dossier local. Active le fond, choisis une photo fixe ou un
  diaporama, règle le mouvement, le voile et le rythme. Jusqu'à 16 photos.

Les réglages sont enregistrés dans `config.json` et appliqués au prochain
démarrage. Retirer une photo depuis les Paramètres supprime aussi la copie
stockée par OMNI.

## Connexions et lecture

Les services web utilisent un profil Chrome local séparé :
`cache/web-profile`. Connecte-toi une fois dans chaque service : le profil
conserve les cookies, donc tu restes connecté aux lancements suivants.

La lecture des vidéos protégées (Crunchyroll, ADN, Spotify) nécessite un vrai
navigateur avec le module DRM Widevine. C'est pourquoi OMNI ouvre ces services
dans une fenêtre Chrome dédiée plutôt que dans une iframe : les sites
interdisent l'affichage intégré et la lecture DRM n'y fonctionne pas.

OMNI ne stocke jamais tes mots de passe : seuls Chrome et les sites les
gèrent, dans le profil local.

## Communauté OMNI

La page **Amis** réunit le compteur de membres et tes relations OMNI.

1. À la première ouverture, connecte Discord. Tant que ce n'est pas fait, le
   lanceur reste verrouillé.
2. Ouvre **Amis**, saisis le pseudo Discord exact d'une personne qui a déjà
   lancé OMNI, puis clique sur **Ajouter**.
3. La personne accepte la demande : vous êtes amis.
4. Lance un jeu depuis OMNI ou écoute de la musique : tes amis voient ton
   activité en direct.

Le nombre de membres et de personnes en ligne est public : il s'affiche aussi
sur l'écran de connexion, avant même d'entrer.

La présence fonctionne dans les deux sens :

- **Jeu** : OMNI vérifie que le processus du jeu lancé depuis OMNI tourne
  encore. Un jeu lancé hors d'OMNI n'est pas détecté. La présence s'arrête
  après la fermeture du jeu, avec une courte tolérance pour les écrans de
  lancement.
- **Musique** : OMNI lit la session multimédia Windows (GSMTC). Spotify, Apple
  Music et les lecteurs qui publient leur morceau dans Windows sont détectés.
- **En ligne** : un membre est considéré en ligne s'il a contacté le service
  dans les 120 dernières secondes. Hors ligne, son jeu et sa musique sont
  masqués ; seul « Hors ligne · il y a … » reste visible.
- **Partage** : l'interrupteur **Partager ma présence** coupe le jeu et la
  musique pour tous tes amis. Ton compte reste connecté.

Tu peux retirer un ami à tout moment depuis sa carte. Si le service social est
momentanément injoignable, OMNI reste utilisable : un bandeau propose de
réessayer et les fonctions d'amis se réactivent dès que la connexion revient.

## Comptes Discord

La page **Comptes** réunit ton profil Discord, les comptes que tu as liés et
les sessions locales de tes services. La connexion Discord est **obligatoire
à la première ouverture** : elle sert d'identité OMNI et débloque le lanceur.
Elle se fait en un clic avec l'application Discord publique intégrée.

1. Ouvre **Comptes → Se connecter avec Discord**.
2. Autorise OMNI dans la page officielle Discord qui s'ouvre.
3. Reviens dans OMNI : ton profil et tes comptes liés apparaissent.

Aucun identifiant d'application à créer pour la plupart des utilisateurs. Les
comptes liés (Crunchyroll, Spotify, YouTube, Steam…) sont récupérés
automatiquement. Pour en ajouter, ouvre **Discord → Paramètres → Connexions**,
lie le service, puis clique sur **Actualiser** dans OMNI.

OMNI transmet ensuite une seule fois ton jeton Discord au service social pour
créer ton profil OMNI. Le service vérifie le jeton auprès de Discord, puis
émet sa propre session : ton jeton Discord n'est jamais stocké sur le serveur.

> **ADN n'est pas un type de connexion Discord.** OMNI ne peut donc pas le
> récupérer par ce moyen. Ouvre ADN depuis **Divertissement** et connecte-toi
> une fois : sa session reste dans le profil Chrome d'OMNI, comme avant.

Les jetons Discord sont chiffrés sur ce PC avec Windows DPAPI dans
`cache/accounts.dat`. Ils ne sont lisibles que par ton compte Windows. Le
bouton **Déconnecter** les supprime et efface aussi ta session sociale
locale : OMNI se reverrouille et te demande de te reconnecter. Tu peux aussi révoquer
l'accès depuis **Discord → Paramètres → Applications autorisées**.

### Utiliser sa propre application Discord (avancé)

L'application publique intégrée convient à la plupart des usages. Si tu
préfères ta propre application :

1. Crée une application sur le
   [portail développeur Discord](https://discord.com/developers/applications).
2. Dans **OAuth2 → Redirects**, ajoute l'adresse exacte affichée par OMNI.
   Par défaut : `http://127.0.0.1:7420/oauth/discord`.
3. Active **Public Client**, copie l'**Application ID** et colle-la dans
   **Comptes → Utiliser une autre application**. Aucun secret client n'est
   demandé.
4. Pour revenir à l'application OMNI : **Comptes → Changer d'application →
   Revenir à l'application Discord OMNI**.

> **Maintenance de l'application publique** : l'application Discord OMNI doit
> déclarer les dix adresses `http://127.0.0.1:7420/oauth/discord` à
> `http://127.0.0.1:7429/oauth/discord` et garder **Public Client** activé.
> Cela permet à OMNI de fonctionner si le port 7420 est déjà occupé.

Guide détaillé, sécurité et dépannage : [DISCORD.md](DISCORD.md).

## Confidentialité

- Le serveur local est limité à `127.0.0.1` et chaque requête de modification
  exige un jeton généré au démarrage.
- La **connexion Discord est obligatoire** pour utiliser OMNI. OMNI contacte
  l'API Discord pour lire ton profil public (`identify`) et tes comptes liés
  (`connections`).
- Les fonctions sociales passent par un **service central OMNI** (Cloudflare
  Workers + D1). Il reçoit ton identifiant Discord, ton pseudo, ton nom
  affiché, l'adresse de ton avatar, ton jeu, ta musique, tes horodatages de
  présence et tes liens d'amitié.
- Ton jeton Discord est envoyé **une seule fois**, en HTTPS, pour vérifier ton
  identité. Il n'est pas stocké par le service. La session OMNI renvoyée est
  stockée localement avec Windows DPAPI dans `cache/social.dat` ; côté serveur,
  seul son hachage SHA-256 est conservé.
- Le jeu et la musique ne sont visibles que par tes amis, et uniquement quand
  tu es en ligne (activité vue dans les 120 dernières secondes). L'interrupteur
  **Partager ma présence** les masque immédiatement.
- Aucune télémétrie, aucune publicité, aucun message Discord lu ou stocké.
- Les jetons Discord sont chiffrés avec Windows DPAPI et ne quittent ce PC que
  pour la vérification décrite ci-dessus. OMNI ne voit jamais tes mots de
  passe Discord, Crunchyroll, ADN, Spotify ou YouTube.
- Les données locales sont stockées dans le dossier d'installation.

## Dossiers

| Chemin | Contenu |
| --- | --- |
| `OMNI.exe` | fenêtre native OMNI (WebView2) |
| `OMNI-Server.exe` | serveur local autonome (aucun Python requis) |
| `native/` | source C# et manifeste de la fenêtre native |
| `Microsoft.Web.WebView2.*.dll` | composants WebView2 |
| `app.py` | serveur local, détection et lancement (secours) |
| `ui/` | interface (HTML, CSS, JavaScript) |
| `tools/media.ps1` | lecture de la session multimédia Windows (GSMTC) |
| `config.json` | favoris, éléments masqués, ajouts, thème et fond |
| `cache/icons/` | icônes extraites |
| `cache/art/` | jaquettes Steam |
| `cache/backgrounds/` | copies locales des photos de fond |
| `cache/accounts.dat` | jetons Discord chiffrés (Windows DPAPI) |
| `cache/social.dat` | session sociale OMNI chiffrée (Windows DPAPI) |
| `cache/media.json` | morceau en cours de lecture (Windows GSMTC) |
| `cache/discord-avatar.png` | avatar Discord mis en cache |
| `cache/webview2/` | données locales de la fenêtre native |
| `cache/web-profile/` | profil des services web et du navigateur |
| `logs/omni.log` | journal du serveur |
| `logs/native.log` | journal de la fenêtre native |

Sous Windows, le dossier d'installation est
`%LOCALAPPDATA%\Programs\OMNI`. La désinstallation supprime `cache/` et
`logs/` ; `config.json` est conservé pour retrouver tes favoris en cas de
réinstallation. Supprime le dossier complet pour repartir de zéro.

## Construire depuis les sources

Prérequis :

- Python 3.10+ et PyInstaller pour le serveur autonome.
- .NET Framework 4.8 (compilateur `csc.exe`) pour la fenêtre native.
- Inno Setup 6 pour l'installateur.

```powershell
.\tools\build_native.ps1     # produit OMNI.exe
.\tools\build_server.ps1     # produit OMNI-Server.exe
.\tools\build_installer.ps1  # produit dist\installer\OMNI-Setup-1.5.1.exe
```

Le service social se déploie séparément depuis `social-worker/` (Cloudflare
Workers + D1). Son adresse doit être inscrite dans `SOCIAL_DEFAULT_URL`
(`app.py`), ou dans `config.json` via `social.server_url`, avant de construire
l'installateur. Guide complet : `social-worker/README.md`.

Pour développer sans installateur :

```powershell
python app.py --debug
```

`OMNI.exe` utilise `OMNI-Server.exe` s'il est présent ; sinon il lance
`pythonw app.py`, ce qui permet de travailler directement depuis les sources.

## Publier sur GitHub

1. Crée un dépôt et pousse les sources. Le fichier `.gitignore` exclut déjà
   `cache/`, `logs/`, `config.json`, `build/` et `dist/`.
2. Crée une Release avec le tag `v1.5.1`.
3. Ajoute l'installateur `dist\installer\OMNI-Setup-1.5.1.exe` comme pièce
   jointe.
4. Ajoute `dist\installer\SHA256SUMS.txt` pour que les utilisateurs puissent
   vérifier le fichier, ainsi que `dist\installer\DISCORD.md`.
5. Copie le contenu de `RELEASE_NOTES.md` dans la description de la Release.
6. Ne joins jamais `cache/`, `config.json` ni `logs/` : ils contiennent tes
   sessions et tes chemins personnels.

## Dépannage

- **La fenêtre ne s'ouvre pas** : lance `OMNI.exe` depuis un terminal pour voir
  l'erreur, puis consulte `logs\native.log` et `logs\omni.log`.
- **Un jeu ne se lance pas** : vérifie qu'il est bien installé, puis utilise
  « Actualiser » dans OMNI. Pour un jeu non détecté, ajoute son `.exe` via
  « Ajouter ».
- **Un service refuse la connexion** : ouvre-le depuis l'onglet
  Divertissement, connecte-toi, puis relance-le. Le profil est conservé.
- **Discord affiche « Invalid OAuth2 redirect_uri »** : si tu utilises
  l'application OMNI par défaut, vérifie les dix adresses de la section
  précédente. Si tu utilises ta propre application, recopie exactement
  l'adresse affichée dans OMNI (même port, sans slash final) dans
  **OAuth2 → Redirects**.
- **La connexion Discord échoue** : vérifie que **Public Client** est activé.
  Si tu utilises ta propre application, vérifie aussi que l'Application ID
  correspond bien à l'application modifiée. Consulte [DISCORD.md](DISCORD.md).
- **Aucun compte lié n'apparaît** : lie le service dans
  **Discord → Paramètres → Connexions**, puis clique sur **Actualiser**.
  ADN n'est pas proposé par Discord : utilise sa session locale.
- **OMNI reste sur « Première connexion »** : vérifie ta connexion Internet et
  que les dix adresses de redirection sont déclarées dans l'application Discord
  OMNI (voir ci-dessus). Si le service social est seul injoignable, la
  connexion Discord doit quand même débloquer le lanceur.
- **Le compteur affiche « — » ou « Service social inactif »** : OMNI n'a pas
  d'adresse de service social, ou le service est momentanément indisponible.
  Vérifie ta connexion puis clique sur **Réessayer** dans **Amis**. En dernier
  recours, renseigne l'adresse du service dans **Amis → Configurer le service**.
- **« Aucun utilisateur OMNI ne correspond à ce pseudo »** : utilise le pseudo
  Discord exact (pas le nom affiché), et vérifie que la personne a déjà lancé
  OMNI au moins une fois.
- **La présence ne s'affiche pas** : le jeu doit avoir été lancé depuis OMNI,
  la musique doit être visible dans la session multimédia Windows (Spotify,
  Apple Music…), et **Partager ma présence** doit être activé. La présence
  disparaît après 120 secondes sans activité ou lorsque le jeu est fermé.
- **Chrome introuvable** : OMNI bascule sur le navigateur par défaut ; les
  sessions peuvent alors différer.
- **Le raccourci Bureau échoue** : vérifie que `OMNI.exe` et `OMNI.vbs` sont
  présents à la racine du projet, puis réessaie depuis les Paramètres.
- **Désinstaller** : Paramètres Windows → Applications → OMNI → Désinstaller,
  ou le raccourci « Désinstaller OMNI » du menu Démarrer.

## Raccourci Bureau

Dans **Paramètres → Raccourci**, OMNI crée `OMNI.lnk` sur le Bureau avec
l'icône du projet. Le raccourci lance `OMNI.exe` s'il est présent, sinon
`OMNI.vbs`.
