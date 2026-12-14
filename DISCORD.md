# Discord dans OMNI

OMNI affiche ton profil Discord et les comptes que tu as liés dans Discord
(Crunchyroll, Spotify, YouTube, Steam, Twitch…). Cette connexion est
**obligatoire à la première ouverture** : sans elle, le lanceur reste
verrouillé. Elle se fait en un clic grâce à l'application Discord publique
intégrée à OMNI, puis sert d'identité pour la communauté OMNI.

## Ce que fait la connexion Discord

- OMNI ouvre la page officielle Discord dans ton navigateur.
- Tu autorises deux lectures : ton profil public (`identify`) et tes comptes
  liés (`connections`).
- OMNI récupère ensuite ton nom, ton avatar et la liste de tes comptes liés.
- Ton identité Discord crée ton profil OMNI : compteur de membres, amis et
  présence. Le service social vérifie ton jeton auprès de Discord puis émet sa
  propre session ; ton jeton Discord n'est pas stocké sur le serveur.
- Les services restent ouverts dans le profil Chrome d'OMNI, avec leurs
  propres sessions.

## Ce que la connexion Discord ne fait pas

- Elle ne donne pas accès à tes mots de passe.
- Elle ne permet pas de se connecter à ta place sur Crunchyroll, Spotify,
  YouTube ou ADN.
- Elle ne récupère pas les sessions de ces services.
- Elle ne lit pas ta liste d'amis Discord ni ta présence Discord. Les amis
  OMNI sont des relations créées dans OMNI, et le jeu ou la musique affichés
  sont détectés localement sur ton PC.
- **ADN n'est pas un type de connexion Discord.** Discord ne propose pas
  d'association ADN : OMNI ne peut donc pas le découvrir automatiquement.
  Ouvre ADN depuis **Divertissement** et connecte-toi une fois ; le profil
  Chrome d'OMNI conserve la session.

## Se connecter

1. Ouvre **Comptes** dans OMNI.
2. Clique sur **Se connecter avec Discord**.
3. Dans la page officielle Discord, autorise OMNI.
4. Reviens dans OMNI : le profil et les comptes liés apparaissent.

Aucune application Discord à créer, aucun Application ID à copier. OMNI
revient automatiquement au premier plan après la connexion. Si l'onglet du
navigateur affiche « Discord connecté », tu peux le fermer.

## Communauté et service social

Après la connexion, OMNI crée automatiquement ton profil sur le service social
central. Il te permet de :

- voir le nombre total de membres et de personnes en ligne ;
- ajouter des amis avec leur pseudo Discord ;
- voir le jeu lancé ou la musique écoutée par tes amis.

Le service reçoit ton identifiant Discord, ton pseudo, ton nom affiché, ton
avatar, ton jeu, ta musique, tes horodatages de présence et tes amitiés. Ton
jeu et ta musique ne sont visibles que par tes amis, et seulement quand tu as
été actif dans les 120 dernières secondes. L'interrupteur **Partager ma
présence**, page **Amis**, les masque immédiatement.

Si le service est indisponible, OMNI reste utilisable après la connexion
Discord : un bandeau dans **Amis** permet de réessayer.

## Utiliser sa propre application Discord (avancé)

L'application publique intégrée convient à la plupart des usages. Si tu
préfères ta propre application :

1. Ouvre le [portail développeur Discord](https://discord.com/developers/applications)
   et connecte-toi.
2. Clique sur **New Application**, donne-lui un nom (par exemple `OMNI`), puis
   accepte les conditions.
3. Dans le menu de gauche, ouvre **OAuth2**.
4. Dans **Redirects**, ajoute l'adresse exacte affichée par OMNI :
   `http://127.0.0.1:7420/oauth/discord`
   - Utilise bien `http`, pas `https`.
   - Ne mets pas de slash final.
   - Si OMNI affiche un autre port (par exemple `7421`), ajoute cette adresse
     exacte à la place, ou en plus.
5. Dans **OAuth2 → General**, active **Public Client**. OMNI n'utilise aucun
   secret client : le flux PKCE en a besoin.
6. Copie l'**Application ID** (un nombre de 15 à 25 chiffres) en haut de la
   page.
7. Dans OMNI, ouvre **Comptes → Utiliser une autre application**, colle
   l'identifiant, puis clique sur **Enregistrer**.
8. Clique sur **Se connecter avec Discord**. Ton navigateur s'ouvre sur la
   page d'autorisation officielle. Accepte, puis reviens dans OMNI.

Pour revenir à l'application OMNI : **Comptes → Changer d'application →
Revenir à l'application Discord OMNI**. Changer d'application déconnecte le
compte Discord actuel ; reconnecte-toi ensuite.

## Comptes liés

Pour ajouter un service :

1. Dans Discord, ouvre **Paramètres utilisateur → Connexions**.
2. Clique sur l'icône du service et suis les étapes de Discord.
3. Reviens dans OMNI → **Comptes**, puis clique sur **Actualiser**.

Les cartes Crunchyroll, Spotify et YouTube affichent alors « Lié à Discord »
lorsque le service correspondant est présent. Les autres comptes (Steam,
Twitch, GitHub, PlayStation…) apparaissent dans la liste des comptes liés.

## Sécurité et stockage

- OMNI utilise OAuth2 avec **PKCE** et un **Public Client** : aucun secret
  d'application n'est stocké.
- Le paramètre `state` est aléatoire, à usage unique et expire après
  15 minutes.
- L'adresse de retour est limitée à `127.0.0.1`, sur le port local d'OMNI.
- Les jetons Discord sont chiffrés avec **Windows DPAPI** dans
  `cache/accounts.dat`. Seul ton compte Windows peut les déchiffrer.
- La session sociale OMNI est elle aussi chiffrée dans `cache/social.dat` ;
  côté serveur, seul son hachage SHA-256 est stocké.
- Le jeton Discord sert une seule fois à vérifier ton identité auprès du
  service social. Il n'y est pas conservé.
- Le mot de passe Discord n'est jamais transmis à OMNI.
- OMNI ne contacte que l'API Discord (`discord.com`) pour le profil et les
  comptes liés, le CDN Discord pour l'avatar, et le service social OMNI pour
  les amis et la présence.

## Déconnecter ou révoquer

- **Déconnecter dans OMNI** : page **Comptes** → **Déconnecter**. OMNI révoque
  le jeton, supprime `cache/accounts.dat` et efface ta session sociale. Le
  lanceur se reverrouille et te demande de reconnecter Discord.
- **Révoquer côté Discord** : **Paramètres utilisateur → Applications
  autorisées** → OMNI → **Déconnecter**.
- **Changer d'application** : OMNI déconnecte le compte actuel lorsque
  l'Application ID change. Reconnecte-toi ensuite.

Désinstaller OMNI supprime `cache/` (donc les jetons Discord). `config.json`
est conservé, mais l'Application ID peut y rester : il n'est pas secret.

## Maintenance de l'application publique

L'Application ID public est défini dans `app.py` par la constante
`DISCORD_DEFAULT_CLIENT_ID`. Ce n'est pas un secret : il peut être partagé par
toutes les installations.

Pour que la connexion en un clic fonctionne sur tous les ports de secours,
l'application Discord **OMNI** doit déclarer ces dix adresses dans
**OAuth2 → Redirects** :

```text
http://127.0.0.1:7420/oauth/discord
http://127.0.0.1:7421/oauth/discord
http://127.0.0.1:7422/oauth/discord
http://127.0.0.1:7423/oauth/discord
http://127.0.0.1:7424/oauth/discord
http://127.0.0.1:7425/oauth/discord
http://127.0.0.1:7426/oauth/discord
http://127.0.0.1:7427/oauth/discord
http://127.0.0.1:7428/oauth/discord
http://127.0.0.1:7429/oauth/discord
```

Discord accepte au maximum dix adresses de redirection par application. Garde
**Public Client** activé et ne mets jamais de secret client dans OMNI. Si
l'application Discord est supprimée ou recréée, remplace la constante par le
nouvel Application ID et reconstruis OMNI.

## Dépannage

### « Invalid OAuth2 redirect_uri »

L'adresse déclarée dans Discord ne correspond pas exactement à celle d'OMNI.
Vérifie :

- `http` et non `https` ;
- le port affiché par OMNI (7420 par défaut) ;
- l'absence de slash final ;
- l'absence d'espace avant ou après l'adresse.

Recopie l'adresse depuis **Comptes** avec le bouton de copie. Si tu utilises
l'application OMNI par défaut, vérifie que les dix adresses de la section
**Maintenance de l'application publique** sont bien déclarées. Si tu utilises
ta propre application, vérifie l'adresse affichée dans **Comptes**.

### « Discord a refusé la connexion »

- Vérifie que **Public Client** est activé.
- Vérifie que l'Application ID vient bien de la même application que celle
  où tu as ajouté l'adresse de redirection.
- Si tu utilises ta propre application, supprime l'ancienne adresse si tu en
  as plusieurs et garde uniquement celle affichée par OMNI.

### « Cette connexion a expiré »

La demande d'autorisation a plus de 15 minutes, ou elle a déjà été utilisée.
Clique de nouveau sur **Se connecter avec Discord**.

### Aucun compte lié

Discord ne renvoie que les comptes explicitement liés dans
**Paramètres utilisateur → Connexions**. Ajoute le service, puis clique sur
**Actualiser** dans OMNI. Si Discord renvoie une erreur, OMNI conserve la
dernière liste connue et affiche un avertissement.

### ADN absent de la liste

C'est normal : ADN ne fait pas partie des types de connexion Discord. Utilise
la session locale d'ADN dans **Divertissement**.

### OMNI redemande Discord à chaque lancement

La connexion est liée au compte Windows et stockée dans
`cache/accounts.dat`. Si ce fichier est supprimé, si l'Application ID change
ou si tu cliques sur **Déconnecter**, OMNI se reverrouille : reconnecte-toi.
Une désinstallation suivie d'une réinstallation efface aussi `cache/`.

### « Service social injoignable »

La connexion Discord a réussi, mais le service des amis ne répond pas. Vérifie
ta connexion Internet, puis clique sur **Réessayer** dans **Amis**. Le reste
d'OMNI continue de fonctionner. Si le problème dure, l'adresse du service est
peut-être absente : renseigne-la dans **Amis → Configurer le service**.

### « Aucun utilisateur OMNI ne correspond à ce pseudo »

Utilise le pseudo Discord exact (pas le nom affiché) et vérifie que la
personne a déjà ouvert OMNI au moins une fois. La recherche ignore les
majuscules et le `@` initial.

### Le navigateur ne s'ouvre pas

OMNI utilise ton navigateur par défaut. Vérifie qu'un navigateur est bien
configuré dans Windows, puis réessaie. Tu peux aussi copier l'adresse de
redirection et la configuration dans un navigateur ouvert manuellement, mais
la connexion doit se terminer sur `127.0.0.1` pour qu'OMNI reçoive le code.

## Références

- [Discord Developer Portal](https://discord.com/developers/applications)
- [Documentation OAuth2 Discord](https://discord.com/developers/docs/topics/oauth2)
- [Comptes liés Discord](https://support.discord.com/hc/fr/articles/229166708)
