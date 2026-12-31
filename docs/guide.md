# Guide de Vigie

Tout ce que fait Vigie, en détail. Pour l'installer, voir le [README](../README.md).

- [Mises à jour et démonstration](#mises-à-jour-et-démonstration)
- [Connexion](#connexion)
- [Traiter les demandes (admins)](#traiter-les-demandes-admins)
- [Agir](#agir)
- [Autres raccourcis](#autres-raccourcis)
- [Filtres](#filtres)
- [Vider la liste](#vider-la-liste)
- [Onglets](#onglets)
- [Menus et barre d'icônes](#menus-et-barre-dicônes)
- [Icônes de la liste](#icônes-de-la-liste)
- [Source du flux](#source-du-flux)
- [Panneaux](#panneaux)
- [Page d'attente](#page-dattente)
- [Console](#console)
- [Plantages](#plantages)
- [Configuration](#configuration)
- [Score](#score)
- [Fonctionnement](#fonctionnement)
- [Lancer le code sous Windows](#lancer-le-code-sous-windows)
- [Lancer le code sous Linux](#lancer-le-code-sous-linux)
- [Lancer le code sous FreeBSD](#lancer-le-code-sous-freebsd)
- [Code](#code)

## Mises à jour et démonstration

À l'ouverture, Vigie dit si une version plus récente existe sur GitHub. La proposition reste visible dans la fenêtre principale jusqu'à ta réponse. Si tu l'acceptes, Vigie télécharge la nouvelle version, l'installe et se rouvre. Le numéro de version s'affiche en haut à gauche : clique dessus pour vérifier de nouveau.

Après une mise à jour, Vigie montre une seule fois ce qui a changé depuis ta version précédente. Aide > « Nouveautés… » rouvre le journal complet. Vigie le relit chaque fois sur GitHub, pour montrer ses dernières corrections ; sans réponse, elle garde la copie livrée avec elle.

| Ta copie | Ce qui se passe |
| --- | --- |
| Installée sous Windows | L'installateur est vérifié puis lancé, sans droit d'administrateur |
| Installée sous macOS | L'image disque est vérifiée, puis Vigie est remplacée dans le dossier Applications |
| Installée sous Linux | Le paquet `.deb` ou `.rpm` est vérifié, puis le système demande le mot de passe d'administrateur |
| AppImage | Le fichier est vérifié, puis remplacé là où il se trouve, sans mot de passe |
| Faite avec `git clone` | `git pull`, sans écraser tes changements locaux |
| Venue du zip | Les fichiers sont remplacés : tes changements dans le code sont perdus |

Sous macOS, glisse Vigie dans Applications avant de l'ouvrir : ailleurs, elle ne peut pas toujours se remplacer, et te le dit. Si macOS refuse le remplacement, autorise Vigie dans Réglages Système > Confidentialité et sécurité > Gestion des apps. Après une mise à jour, macOS peut te redemander l'accès au mot de passe gardé dans le trousseau, car Vigie n'est pas signée auprès d'Apple.

L'AppImage n'est pas installée : le menu Vigie > « Ajouter au menu des applications » la range parmi tes autres logiciels. Si tu déplaces le fichier, recommence. Dans un dossier où tu n'as pas le droit d'écrire, Vigie ne peut pas la remplacer et ouvre la page des versions.

Elle a besoin de FUSE, déjà présent avec la plupart des bureaux. Si elle ne s'ouvre pas, installe le paquet `fuse3` de ta distribution, ou lance-la dans un terminal avec `./Vigie-x86_64.AppImage --appimage-extract-and-run`.

Elle s'ouvre aussi sous Gentoo et Void Linux (glibc). Sous NixOS, passe par `appimage-run` :

```sh
nix-shell -p appimage-run --run "appimage-run ./Vigie-x86_64.AppImage"
```

Vigie y remplace aussi son fichier, mais il faut parfois la rouvrir toi-même après une mise à jour.

Sur une machine ARM, comme un Raspberry Pi, prends les fichiers `arm64` ou `aarch64`. Il faut un système en 64 bits, avec la glibc 2.39 au moins : Raspberry Pi OS 13, Debian 13, Ubuntu 24.04 ou Fedora. Vigie s'y met à jour de la même façon.

Deux cas demandent une dernière installation à la main : les versions installées avant la 1.5.0, et les paquets `.deb` de la 1.6.0 à la 1.6.4.

`Essayer la demonstration.pyw` ouvre Vigie avec des pages et des comptes inventés, sans contacter Wikipédia. Sous Linux, lance `./vigie.sh --demo`.

## Connexion

La fenêtre d'authentification s'affiche à chaque ouverture et attend ta validation. Coche « Se souvenir de mon nom et de mon mot de passe » pour les retrouver préremplis. La fermer sans rien choisir quitte Vigie. Pour changer de compte ou te déconnecter, clique sur ton nom en haut à droite. Vigie se ferme alors et revient à l'écran de connexion. La déconnexion ne touche pas à la session de ton navigateur.

### Avec le navigateur

« Se connecter avec le navigateur » ouvre la page d'autorisation de Wikimedia (OAuth 2.0). Vigie ne voit pas ton mot de passe, et n'obtient que les droits affichés sur cette page.

- **Validation en attente :** tant que les administrateurs OAuth de Wikimedia n'ont pas validé Vigie, le bouton reste grisé.
- L'accès dure 4 heures et reste en mémoire : il n'est écrit nulle part. Vigie te propose ensuite de te reconnecter.
- La réponse arrive sur `http://127.0.0.1:47815`, une adresse de ton ordinateur que Vigie n'écoute que pendant la connexion.
- Pour retirer l'accès, passe par [Spécial:OAuthManageMyGrants](https://meta.wikimedia.org/wiki/Special:OAuthManageMyGrants).

### Avec un mot de passe

Deux identifiants sont possibles : ton compte normal, avec double authentification si besoin, ou un mot de passe de robot, sous la forme `Compte@robot`.

Le mot de passe est gardé dans le Gestionnaire d'identification de Windows, dans le trousseau d'accès du Mac ou, sous Linux, dans le trousseau de clés du bureau (GNOME, KDE…). Vigie ne l'écrit jamais elle-même dans un fichier. Sans trousseau, elle le redemande à chaque ouverture. Les clés de sécurité ne sont pas prises en charge : utilise alors un mot de passe de robot.

Un mot de passe de robot se crée sur [Spécial:BotPasswords](https://fr.wikipedia.org/wiki/Special:BotPasswords). Coche « Modifier des pages existantes », « Créer, modifier et déplacer des pages » et « Révoquer des modifications sur des pages ». Pour un compte administrateur, ajoute « Supprimer les pages, les révisions et les entrées du journal » « Bloquer et débloquer des utilisateurs » et « Protéger et déprotéger des pages ».

L'adresse de ta page utilisateur accompagne chaque requête, car Wikimedia limite à 10 requêtes par minute les outils sans contact. Sans nom, Vigie fonctionne au ralenti.

### Lecture seule

Vigie n'agit que pour les comptes autopatrouillés, les révocateurs, les administrateurs et les robots. Avec un autre compte, tu peux tout consulter, filtrer, suivre ou masquer, et ouvrir les pages dans ton navigateur, mais rien n'est publié : « Lecture seule » s'affiche en haut, les actions sont grisées et leur survol en donne la raison. Le statut est lu à la connexion ; si tu viens de l'obtenir, reconnecte-toi.

## Traiter les demandes (admins)

En haut de l'écran de connexion, choisis « Traiter les demandes (admins, bêta) » au lieu de « Surveiller les modifications ». Ce mode est en version bêta : il peut encore se tromper ou changer. Vigie vérifie que ton compte est administrateur sur frwiki, et refuse d'ouvrir ce mode sinon. Il exige une connexion. Ton choix est retenu pour la prochaine ouverture. Pour passer d'un mode à l'autre, clique sur ton nom en haut à droite : dans la surveillance, choisis ensuite « Changer de compte ou de mode ».

La liste réunit huit pages (suppression immédiate, vandalisme en cours, protection, intervention sur une page protégée, requêtes aux administrateurs, restauration, fusion et purge d'historique), les pages qui portent un bandeau de suppression immédiate et les demandes de déblocage. Elle s'actualise toutes les deux minutes, ou avec F5. Ctrl+F cherche une page ou un compte, Entrée ou un double-clic ouvre la demande dans ton navigateur, à sa section.

« Masquer », la touche M ou un clic droit retirent une demande de toutes les listes, sur cet ordinateur seulement : elle reste sur Wikipédia. L'onglet « Masquées » la garde, et « Réafficher » la remet en place.

- L'état vient du modèle placé en tête de la demande, ou de la rubrique où elle se trouve.
- Une suppression immédiate est « Traitée » si la page n'existe plus.
- Un signalement est « Traité » si le compte a été bloqué sur tout le site après la demande, ou au plus une heure avant. Un blocage partiel ou plus ancien est indiqué, sans clore la demande.
- Vigie ne voit ni le blocage d'une plage d'adresses IP, ni le verrouillage global d'un compte.
- Ce mode ne publie rien pour l'instant.

## Agir

Vigie démarre en mode **Essai** : elle décrit chaque action sans rien publier, et un bandeau le rappelle en haut de la fenêtre. Le mode **Réel**, en haut à droite ou par le bouton du bandeau, publie tout de suite.

| Touche | Effet |
| --- | --- |
| R | Révoquer, ou annuler si la révocation est impossible |
| E | Faire de même, puis avertir pour vandalisme |
| M | Révoquer avec un motif, sans message |
| Maj+M | Écrire un motif, sous le diff |
| L | Choisir un message à laisser au compte, sans révoquer |
| N | Accueillir un nouveau compte |
| S | Supprimer une nouvelle page, ou demander sa suppression |
| Maj+P | Protéger la page, ou demander sa protection |
| Maj+B | Renvoyer un article au brouillon de son créateur |
| B | Bloquer le compte, ou le signaler aux administrateurs |

- La révocation demande le droit `rollback` et une page que personne d'autre n'a modifiée depuis. Sinon, Vigie annule toutes les modifications successives du compte.
- E dépose {{Avertissement vandalisme}}, puis {{Dernier avertissement vandalisme}} si le compte a déjà été averti depuis moins de sept jours. Après un dernier avertissement, Vigie propose de bloquer ou de signaler le compte.
- Si la page a changé depuis l'affichage du diff, rien n'est publié et la modification revient dans la liste.
- Une confirmation est demandée pour un compte de confiance ou pour ta propre modification.

### Motif de révocation

« Motif » (M) propose des motifs tout prêts, dont les tiens, et montre sous le diff le champ « Motif personnalisé ». Ce que tu y écris va dans le résumé de la révocation : remplis-le, puis clique sur « Révoquer avec ce motif » ou appuie sur Entrée. Il vaut aussi pour R et pour E. Maj+M l'ouvre directement, Échap l'efface et le cache. Configuration > Général permet de le garder toujours affiché.

Un motif n'envoie aucun message. Pour en laisser un, choisis-le avec L avant de révoquer : Vigie reste alors sur la modification.

### Modifications à la suite

Quand un compte modifie plusieurs fois une page sans que personne n'intervienne, Vigie réunit ses modifications sur une ligne et dans un seul diff. Une étiquette dit combien.

- Vigie lit les 30 dernières versions de la page. « 30 modifications d'affilée ou plus » signifie que la série a pu commencer avant : la révocation l'enlève en entier, y compris ce que le diff ne montre pas. Vigie te prévient d'abord.
- Affichage > « Réunir les modifications d'un même compte » se décoche pour avoir une ligne et un diff par modification.
- La révocation de MediaWiki enlève toujours toute la série. Sans réunion, Vigie dit donc combien de modifications partiront, et propose d'annuler seulement celle affichée. frwiki peut refuser cette annulation si une modification suivante touche le même passage.

### Aperçu de la page

« Aperçu », au-dessus du diff, montre la page mise en forme, telle que cette version l'affiche. Il s'ouvre d'office pour une nouvelle page, et V passe d'une vue à l'autre. Cet aperçu est simplifié : ni images, ni palettes, et ses liens ne s'ouvrent pas. L'adresse d'un lien externe s'affiche au survol. A ouvre la vraie page.

### Messages

- « Aperçu avant chaque message », dans le menu Modification, montre chaque message tel que frwiki l'affichera avant de l'envoyer, et signale les modèles introuvables. Il vaut pour E, M, L et N. Les fenêtres de suppression et de blocage ont un bouton « Voir le message ».
- N dépose {{Bienvenue nouveau}}, ou {{Bienvenue IP méritante}} pour un compte temporaire. Rien ne part si le compte a déjà une page de discussion.
- L n'envoie rien si le compte a reçu un autre message depuis l'affichage.

### Modifications relues

K marque la modification affichée comme relue, puis passe à la suite. Espace passe à la suite sans rien marquer.

- Avec le droit de relire (autopatrouillés et administrateurs), frwiki l'inscrit au journal des relectures, et les autres patrouilleurs le voient. Si le diff réunit plusieurs modifications du compte, elles sont toutes marquées.
- Sans ce droit ou sans connexion, le bouton s'appelle « Lue » et rien n'est publié : seule Vigie s'en souvient, jusqu'à sa fermeture.
- Un mot de passe de robot doit accorder ce droit : coche « Vérifier (patrouiller) des modifications ».

### Masquer un compte ou une page

« Masquer ce compte », sous le diff, retire ses modifications de la liste, même après la fermeture de Vigie. La même commande est dans le menu Contributeur et au clic droit sur une ligne. « Annuler » revient dessus aussitôt, et Configuration > Masqués montre la liste complète. C'est aussi le moyen de ne plus voir les modifications d'un compte à qui tu fais confiance.

Une page se masque de la même façon, par le menu Page ou un clic droit. Dans Configuration > Masqués > Pages, une étoile remplace n'importe quel texte : « Utilisateur:*/Brouillon* » vise tous les brouillons. « Ajouter les bacs à sable » masque ceux de l'aide et du projet, sous-pages comprises.

I ignore un compte seulement jusqu'à la fermeture. Suivre un compte ou une page masqués les réaffiche, et une page suivie montre toutes ses modifications.

### Contributions du compte

Le panneau « Contributions » montre les dernières modifications du compte affiché, et celles déjà annulées. Un clic en ouvre une dans un onglet, où toutes les actions sont possibles.

### Filtres anti-abus

Le panneau « Compte » montre les filtres que le compte a déclenchés en 90 jours. Un clic ouvre l'entrée du journal sur frwiki.

- « Bloquée » : la modification n'a pas été publiée et n'est donc dans aucun historique.
- « Avertie » : le compte a vu un avertissement. Il a pu publier quand même.
- « Balisée » ou « notée » : la modification a été publiée.
- Un filtre ne prouve pas un vandalisme : certains visent une simple erreur de syntaxe. Les « Filtres de test » de frwiki, qui ne reprochent rien, ne sont pas montrés.

### Surveillance

Maj+U suit le compte affiché, Maj+A suit la page. Leurs modifications passent en haut de la liste, malgré les filtres, avec une icône en forme d'œil. Ctrl+L montre la liste des suivis. Ils sont gardés dans `suivis.json`, à côté des réglages. Vigie ne voit que les modifications publiées pendant qu'elle est ouverte.

### Mes actions

Le panneau « Mes actions » (Ctrl+J) montre ce que tu as fait depuis l'ouverture, échecs et essais compris, puis tes révocations et annulations plus anciennes, lues sur frwiki. Un clic ouvre le diff ou la page. Les échecs et les essais s'effacent à la fermeture.

Si une révocation, une suppression, un blocage, une protection, un renvoi au brouillon ou un message ne passe pas, une grande fenêtre le dit, avec la raison. « Revoir la modification » la remet à l'écran quand elle est revenue dans la liste. « Résultat incertain » veut dire que la réponse de Wikipédia s'est perdue : regarde l'historique avant de recommencer.

« Annuler » y remet en place une modification révoquée par erreur. Ctrl+Z vise la dernière. Vigie demande confirmation, et propose de retirer aussi le message envoyé avec la révocation. Rien n'est publié si la page a changé depuis, et le message reste si quelqu'un a écrit à la suite. Pour tes retours d'avant l'ouverture, le bouton n'apparaît que s'ils sont toujours la dernière version de la page ; un message éventuel est alors à retirer à la main.

### Contributeurs annulés récemment

Si un autre compte annule la modification affichée ou change la page pendant que tu l'examines, un message au-dessus du diff dit qui, et les boutons s'accordent au nouvel état de la page. Une étiquette « Retour de… » signale une annulation faite sur la page dans les dix dernières minutes : son auteur la surveille peut-être encore.

Une icône rouge dans la liste signale un compte dont au moins une modification a été annulée dans les dernières 24 heures. Le panneau « Compte » donne leur nombre, y compris pour les comptes de confiance, sans icône dans la liste. Vigie relit cette information toutes les deux minutes. Elle ne change pas le score : l'annulation peut être une erreur, ou venir du compte lui-même.

### Notifications

Vigie vérifie chaque minute tes notifications et ta page de discussion, et t'avertit en haut du diff. « Voir » ouvre la page concernée dans ton navigateur.

- Avec un mot de passe de robot, coche le droit « Afficher mes notifications ». Sans lui, Vigie ne signale que les messages sur ta page de discussion.
- Menu Vigie > « Prévenir des notifications » arrête ces avertissements.

### Nouvelles pages

Les [filtres](#filtres) permettent de n'afficher que les nouvelles pages, ou de les retirer. S ouvre le choix du motif, repris des critères de suppression immédiate de frwiki.

- Avec le droit de suppression, Vigie supprime la page.
- Sans ce droit, Vigie pose {{Suppression Immédiate}} et inscrit la page sur [Wikipédia:Demande de suppression immédiate](https://fr.wikipedia.org/wiki/Wikipédia:Demande_de_suppression_immédiate).
- S ne vaut que pour une page créée par le compte affiché, et rien ne part si elle a changé depuis son affichage.
- Pour les motifs G1, G2, G3, G11 et A11, Vigie propose de prévenir le créateur.

### Protection

Maj+P lit la protection en place, puis propose un niveau, une durée et un motif, repris des listes de frwiki.

- Le niveau vaut pour la modification et le renommage. Si la page n'existe plus, il vaut pour sa création.
- Une page déjà protégée peut aussi être déprotégée. Rien ne part si sa protection a changé entre-temps.
- Vigie n'ajoute pas le cadenas dans l'article : un robot s'en charge d'habitude.
- Une protection en cascade se règle sur frwiki.
- Sans le droit de protéger, Vigie inscrit la page sur [Wikipédia:Demande de protection de page](https://fr.wikipedia.org/wiki/Wikipédia:Demande_de_protection_de_page), sauf si une demande y attend déjà.

Le panneau « Agir » signale une page souvent annulée : au moins trois comptes dont une modification a été annulée, en deux retours ou plus, sur les cinq derniers jours. Il propose alors Maj+P. Ce n'est qu'un signal : lis l'historique, car il peut s'agir d'un désaccord entre contributeurs. Rien n'apparaît si la page est déjà protégée, ni pour les discussions et les pages du projet.

### Nettoyage après un blocage

Une fois le compte bloqué, Vigie montre ce qu'il laisse en place : les modifications qui sont toujours la dernière version de leur page, et les pages qu'il a créées. Un clic sur une ligne affiche son diff. Coche les pages à nettoyer, puis valide : Vigie les traite une par une, sans envoyer de message.

- Les pages au score de 60 ou plus sont cochées d'avance, un seuil réglable dans la [configuration](#configuration). Vérifie-les quand même.
- Les modifications successives du compte sur une page sont annulées ensemble.
- Une page modifiée entre-temps n'est pas touchée.
- Une page créée par le compte ne peut pas être révoquée : « Examiner » l'ouvre dans un onglet.
- Vigie lit les 50 modifications et les 50 créations les plus récentes.

Contributeur > « Nettoyer ses modifications… » ouvre la même fenêtre pour le compte affiché, par exemple s'il est déjà bloqué.

### Renvoi au brouillon

Ce renvoi est proposé seulement quand la modification affichée crée la page. Maj+B renomme alors l'article en « Utilisateur:Créateur/Brouillon/Titre », avec le motif que tu choisis. Si ce titre est pris, Vigie ajoute « (2) ».

- L'article peut avoir été retouché par d'autres : seul compte celui qui l'a créé, d'après l'historique. Si l'historique dépasse 30 versions, Vigie refuse.
- Une page créée par un compte temporaire ou une adresse IP n'est jamais renvoyée au brouillon.
- Un administrateur ne laisse pas de redirection. Sinon, elle reste, et Vigie propose de demander sa suppression.
- Vigie n'envoie pas de message : OrlodrimBot prévient d'habitude le créateur en quelques minutes.
- Les catégories de l'article restent actives dans le brouillon : pense à les désactiver.

### Blocage

B ouvre le choix de la durée et du motif. Pour un compte temporaire, 3 mois et « Vandalisme » sont proposés ; pour un compte enregistré, tout est à choisir. La création de compte est bloquée et le blocage automatique activé, comme d'habitude sur frwiki. Le message laissé est {{Bloqué}} ou {{Compte bloqué indéfiniment}}.

Sans le droit de blocage, B prépare une demande sur [Wikipédia:Vandalisme en cours](https://fr.wikipedia.org/wiki/Wikipédia:Vandalisme_en_cours).

### Tes messages et tes motifs

La page « Messages » de la [configuration](#configuration) (Ctrl+,) permet d'ajouter les tiens. Ils sont proposés à la suite de ceux de frwiki. « Ne plus proposer » retire des menus un message ou un motif fourni par Vigie ; les deux avertissements de la touche E restent. La fenêtre montre aussi les messages fournis par Vigie, en lecture seule ; « Copier pour modifier » en fait une version à toi.

| Genre | Où il apparaît | Ce qu'il contient |
| --- | --- | --- |
| Avertissement | Touche L, et touche M s'il a un motif | Message au compte, et motif de révocation si tu veux |
| Suppression | Touche S | Motif du journal, et message au créateur si tu veux |
| Blocage | Touche B | Motif du journal, et message à la place de {{Bloqué}} si tu veux |
| Accueil | Touche N | Message au nouveau compte, et résumé si tu veux |
| Signalement | Touche B, sans le droit de blocage | Motif de la demande |

- Un message est du wikicode : un texte, ou un modèle comme `{{subst:Mon modèle|1=$page}}`.
- Vigie remplace `$page`, `$compte`, `$version` (numéro de la modification) et `$duree` (blocage), et ajoute la signature s'il n'y en a pas.
- Un avertissement personnel ne compte pas dans les niveaux de la touche E, sauf si son modèle porte le marqueur de niveau de frwiki.
- Ils sont gardés dans `messages.json`, à côté des réglages.

## Autres raccourcis

Pour ne pas revenir à l'aide, épingle les touches que tu oublies : dans F1, l'épingle à droite d'une touche la garde écrite en bas de la fenêtre, avec son action. Un clic dessus fait la même chose que la touche.

Ce sont les touches d'origine : la [configuration](#configuration) permet de les changer. Sur un Mac, ⌘ remplace Ctrl, sauf pour Ctrl+Tab.

| Touche | Effet |
| --- | --- |
| Espace | Marquer comme vue et passer à la suivante |
| K | Marquer comme relue et passer à la suivante |
| Retour arrière | Revenir à la précédente |
| ↑ ↓ | Parcourir la liste sans marquer |
| Ctrl+T | Ouvrir la suivante de la liste dans un nouvel onglet |
| O | Garder la modification dans un onglet |
| Ctrl+Tab, Ctrl+W | Onglet suivant, fermer l'onglet |
| I | Ignorer ce compte jusqu'à la fermeture |
| V | Changer de vue : côte à côte, unifié ou aperçu de la page |
| F5 | Actualiser la liste et la modification affichée |
| P | Mettre le flux en pause ou le reprendre |
| C | Afficher ou masquer la console |
| D, A, H | Ouvrir le diff, l'article ou l'historique dans le navigateur |
| U, T | Ouvrir les contributions ou la discussion du compte |
| Maj+U, Maj+A | Suivre le compte ou la page |
| Ctrl+L | Comptes et pages suivis |
| Ctrl+J | Panneau « Mes actions » |
| Ctrl+Z | Annuler ta dernière révocation, faite par erreur |
| Ctrl+, | Configuration |
| F1 | Aide |

## Filtres

« Filtres », en haut de la liste, choisit ce qu'elle montre. Chaque changement s'applique tout de suite et reste d'une session à l'autre.

| Filtre | Choix |
| --- | --- |
| Score | Tous, ou à partir du risque moyen ou élevé |
| Pages | Articles seulement, ou toutes |
| Nouvelles pages | Avec le reste, sans elles, ou seulement elles |
| Comptes | Temporaires, non autoconfirmés, autoconfirmés mais pas autopatrouillés, autopatrouillés et plus, robots |
| Contributions du compte | Sans limite, ou un maximum de ton choix |

Un compte ou une page que tu suis reste toujours visible. Les robots n'apparaissent qu'à partir du moment où tu coches leur case.

### Profils

En bas de la même fenêtre, donne un nom à tes filtres, puis « Enregistrer ». Un bouton à ce nom apparaît au-dessus de la liste : un clic remet ces filtres, un second revient à ceux d'origine. Pour changer un profil, règle les filtres et enregistre-les sous le même nom. Il y en a huit au plus.

## Vider la liste

« Vider », en haut de la liste, retire d'un coup toutes les modifications qu'elle montre. « Annuler » les remet, sauf celles dépassées entre-temps. Les onglets restent ouverts, et ce que tes filtres cachaient reste en attente.

## Onglets

Un onglet garde une modification ouverte pendant que tu continues dans la liste. Le bouton « + » au bout de la barre ouvre la modification suivante de la liste dans un nouvel onglet et l'affiche ; celle que tu lisais reste dans son onglet. Pour garder la modification affichée, appuie sur O. Pour une autre ligne, clique avec le bouton du milieu, ou passe par son clic droit. La modification quitte alors la liste.

L'onglet « Flux » suit la liste. Les actions et les panneaux portent toujours sur l'onglet affiché. Espace, Ctrl+W, ou une action menée à bien ferment cet onglet ; ⌫ remet la dernière modification fermée dans la liste. Les onglets ne sont pas gardés à la fermeture de Vigie.

## Menus et barre d'icônes

Les menus et la barre d'icônes, en haut de la fenêtre, donnent accès aux mêmes actions que les touches. Chaque icône porte son nom ; si la fenêtre est étroite, celles de droite le perdent d'abord. Affichage > « Noms sous les icônes » les masque tous. Le survol d'une icône affiche son nom complet et sa touche. Une action impossible pour la modification affichée, ou faute de droits, est grisée.

## Icônes de la liste

Chaque ligne de la liste porte deux icônes. L'espace de noms se lit dans le titre. Le survol de la ligne et l'aide (F1) donnent leur nom.

| Ordre | Types |
| --- | --- |
| Contribution | Modification, création de page, révocation ou annulation |
| Contributeur | Compte temporaire, nouveau compte, autopatrouillé, robot, compte enregistré |

Une nouvelle page a un fond bleu pâle et la mention « Nouvelle page », une révocation un fond violet pâle et la mention « Révocation ». Configuration > Apparence permet de retirer ce fond et ces mentions.

À droite, les octets ajoutés sont en vert et les octets retirés en rouge, en gras à partir de 1 000.

Au-dessus du diff, les balises de Wikipédia sont en français. Celles qui se répètent sont réunies, et celles qui ne disent que l'éditeur utilisé sont cachées. Le survol du résumé les donne toutes, sous leur vrai nom.

Tout ce que Vigie publie en ton nom porte la balise « Vigie », comme le font LiveRC et Huggle, dès que cette balise existe sur Wikipédia. Elle permet de retrouver ces actions dans les modifications récentes, les historiques et les journaux.

Un compte est « nouveau » s'il a moins de 10 modifications ou moins de 4 jours. Ces seuils se règlent en haut de `vigie/genres.py`. Les administrateurs et les révocateurs ont l'icône des autopatrouillés, avec leur propre nom.

« Création de page » vaut aussi pour les retouches du créateur, tant que personne d'autre n'a modifié la page. Le panneau « Historique » donne le statut de chaque compte.

## Source du flux

Le bouton à côté de la pause, ou le menu File, choisit d'où viennent les modifications.

| Source | Particularité |
| --- | --- |
| API | Choix par défaut, relue toutes les 4 secondes |
| EventStreams | Temps réel de Wikimedia. Reçoit tous les wikis, soit environ 35 Ko/s |
| XmlRcs | Temps réel, serveur de Huggle. Connexion non chiffrée |
| IRC | Temps réel, salon `#fr.wikipedia` d'irc.wikimedia.org. Connexion non chiffrée |

Aucune source en temps réel ne donne les balises ni les scores : Vigie les demande à l'API quelques secondes après. Elle relit aussi l'API chaque minute pour rattraper un oubli. Si la source tombe ou se tait, l'API prend le relais et Vigie retente la connexion.

Rien de ton compte n'est envoyé à XmlRcs ni à IRC.

## Panneaux

Le panneau « Agir » réunit les actions possibles sur la modification affichée, et dit pourquoi un retour est impossible ou quel message « Avertir » enverra. Comme ses actions sont aussi dans la barre du haut, il est fermé au départ : Affichage > Panneaux l'ouvre. Sans lui, le survol de « Révoquer » et « Avertir » donne les mêmes explications.

Le diff reste au centre. Autour, huit panneaux se placent où tu veux : Liste, Score, Agir, Compte, Contributions, Historique, Console et Mes actions.

- **Déplacer** : fais glisser le panneau par sa barre de titre. Un cadre bleu montre où il se posera.
- **Empiler** : dépose-le sur un autre panneau, ils se partagent la place avec des onglets.
- **Détacher** : dépose-le hors des bords, ou clique sur la flèche de sa barre. Il devient une fenêtre à part, par exemple sur un deuxième écran. Les raccourcis y marchent aussi.
- **Redimensionner** : tire sur l'espace entre deux panneaux.
- **Masquer ou remontrer** : la croix du panneau, ou le menu Affichage > Panneaux.

Un double-clic sur la zone vide à côté des menus agrandit ou réduit la fenêtre.

Vigie retrouve ta disposition à l'ouverture suivante. Affichage > Panneaux > Disposition d'origine remet tout en place.

## Page d'attente

Quand aucune modification n'est ouverte, Vigie affiche une image et une phrase. « Personnaliser », sur cette page, ou Affichage > « Page d'attente… » permet de choisir ta propre image (PNG, JPEG, GIF, WebP, BMP ou SVG) et ta phrase, de les masquer, ou de remettre la poire. L'image est copiée à côté des réglages ; un GIF reste fixe.

## Console

La console montre ce que Vigie fait en arrière-plan : requêtes et leur durée, modifications reçues, scores, actions, connexions et mises à jour. « Sans les requêtes » et « Alertes » réduisent l'affichage, « Copier » prend la sélection ou toute la console.

Elle garde les 1 000 dernières lignes jusqu'à la fermeture, sans les écrire sur le disque. Les mots de passe, codes et jetons n'y figurent jamais.

## Plantages

Le système ne copie pas la mémoire de Vigie si elle plante, car le mot de passe et la session s'y trouvent. À la place, Vigie note l'endroit du code où elle s'est arrêtée. Au lancement suivant, « Voir » montre le rapport : versions, système et fonctions en cours. Il ne contient ni compte, ni page, ni chemin personnel. « Ouvrir un ticket » le recopie sur GitHub, et rien n'est publié avant que tu ne l'envoies.

`vigie.log`, dans le dossier des réglages, et la console ne contiennent ni mot de passe ni jeton, mais citent des comptes et des pages.

## Configuration

Menu Vigie > « Configuration… », ou Ctrl+,. Rien ne change avant « Enregistrer ». « Réglages d'origine » remet la page affichée comme à la première ouverture.

| Page | Ce qu'elle règle |
| --- | --- |
| Général | Réunion des modifications, page d'attente, source du flux, champ du motif personnalisé, retour au mode Essai à chaque ouverture, aperçu des messages, notifications |
| Apparence | Style, couleur d'accent, taille de l'interface (à la prochaine ouverture), noms sous les icônes, couleurs, taille et police du diff, liste compacte, fonds de la liste |
| Alertes | Scores à partir desquels le risque est moyen ou élevé, pages cochées d'avance après un blocage, et conditions pour proposer une protection |
| Mots | [Mots à surveiller](#mots-à-surveiller) et points qu'ils ajoutent au score |
| Raccourcis | Touche de chaque action |
| Messages | [Tes messages et tes motifs](#tes-messages-et-tes-motifs) |
| Masqués | Comptes et pages que la liste ne montre jamais |
| Sauvegarde | Export, import et dossier des fichiers de Vigie |

- **Raccourcis** : clique sur une touche, puis presse la nouvelle. Suppr n'en laisse aucune, Échap renonce. Si la touche sert déjà, Vigie demande avant de la retirer à l'autre action. Les combinaisons avec Alt, les flèches, Tab et Entrée ne sont pas acceptées.
- **Export** : le fichier contient ce que tu coches, tel que la fenêtre le montre. Il n'a ni nom de compte, ni mot de passe, ni image de la page d'attente. Les comptes et les pages que tu suis ou masques ne sont pas cochés d'avance : ce sont des noms de comptes et de pages.
- **Import** : les réglages remplacent les tiens, les messages et les comptes ou pages suivis ou masqués s'ajoutent. Un fichier sans mot à surveiller ni profil de filtres garde les tiens. Relis les messages venus de quelqu'un d'autre avant d'enregistrer.

## Score

Le score va de 0 à 100. C'est la moyenne de deux modèles de Wikimedia, ORES (« damaging », entraîné pour frwiki) et Lift Wing (« revert risk »), corrigée par quelques règles :

| Situation | Points |
| --- | --- |
| Page blanchie ou contenu remplacé | +15 |
| Plus de la moitié de la page retirée | +10 |
| Section ou références supprimées, selon les balises de frwiki | +5 |
| Mot surveillé dans le texte ajouté | +20, au choix |
| Retour à une version antérieure | −15 |
| Compte de plus de 1 000 modifications | −10 |
| Compte de confiance (autopatrouillé, révocateur, administrateur) | −30 |

Lift Wing compare une version à la précédente : une page tout juste créée n'a que le score d'ORES.

Un score passe en risque moyen à 35 et en risque élevé à 60. La [configuration](#configuration) permet de changer ces seuils.

Le panneau « Score » détaille chaque score. Un score élevé signale une modification à regarder, il ne prouve pas un vandalisme.

### Mots à surveiller

Configuration > Mots contient ta liste, un mot ou une expression par ligne. Elle est vide au départ.

- Seuls les mots entiers sont trouvés, sans tenir compte des majuscules ni des accents. Une étoile remplace la suite : « vend* » trouve « vendeur ».
- Vigie ne regarde que le texte ajouté. Un mot retiré ou seulement déplacé ne compte pas.
- Les points s'ajoutent une seule fois par modification. Tu choisis combien, ou aucun pour seulement surligner.
- Pour trouver ces mots, Vigie lit d'avance les diffs de la liste, un à la fois : le score peut donc monter quelques secondes après l'arrivée d'une ligne. Il faut être connecté ; sinon, seul le diff que tu ouvres est examiné.

## Fonctionnement

- La liste est vide à chaque ouverture : elle ne montre que les modifications publiées depuis.
- Les modifications successives d'un même compte sont réunies dans un seul diff.
- Une modification annulée par quelqu'un d'autre quitte la liste, comme une page supprimée. Vigie le vérifie d'elle-même, F5 le fait tout de suite.
- Une modification quitte la liste au bout de deux heures.

Réglages et journal d'erreurs : `%APPDATA%\Vigie` sous Windows, `~/Library/Application Support/Vigie` sous macOS, `~/.config/Vigie` sous Linux.

## Lancer le code sous Windows

1. Installe [Python](https://www.python.org/downloads/) 3.10 ou plus récent s'il manque.
2. Double-clique sur `Vigie.pyw`. Une fenêtre montre l'avancement. Le premier lancement installe l'interface dans le dossier de Vigie. Si Windows ne sait pas ouvrir ce fichier, Python manque.
3. Connecte-toi dans la fenêtre d'authentification, ou choisis « Consulter sans connexion ».

## Lancer le code sous Linux

Il faut Python 3.10 ou plus récent et un bureau X11 ou Wayland. Sous Debian, Ubuntu ou Mint :

```sh
sudo apt install git python3-venv python3-tk libxcb-cursor0
```

Sous Fedora :

```sh
sudo dnf install git python3-tkinter xcb-util-cursor
```

Sous openSUSE, avec `sudo zypper install`, les paquets sont `git`, `python3-tk` et `libxcb-cursor0`. Sous Arch, avec `sudo pacman -S`, ce sont `git`, `tk` et `xcb-util-cursor`.

Puis, dans tous les cas :

```sh
git clone https://github.com/Aelxen/vigie.git
cd vigie
./vigie.sh
```

`vigie.sh` est à la racine du dépôt, à côté de `Vigie.pyw`, et non dans le sous-dossier `vigie/`, qui contient le code. Il choisit un Python assez récent, puis `Vigie.pyw` installe les composants dans un dossier à part.

Tu utilises [uv](https://docs.astral.sh/uv/) ? Cette commande, lancée depuis la racine du dépôt, s'en passe :

```sh
uv run --no-project --with-requirements requirements.txt python -m vigie
```

`python3-tk` ou `python3-tkinter` sert à la fenêtre d'avancement ; sans lui, l'avancement s'écrit dans le terminal. `./vigie.sh --menu` ajoute Vigie au menu des applications. Si tu déplaces le dossier, relance cette commande.

## Lancer le code sous FreeBSD

Il n'y a pas d'installateur : Vigie utilise les paquets du système. Avec un bureau X11 :

```sh
sudo pkg install git py312-pyside6 py312-keyring py312-tkinter
git clone https://github.com/Aelxen/vigie.git
cd vigie
./vigie.sh
```

Si `pkg` ne trouve pas ces noms, `pkg search pyside6` donne le numéro de Python à utiliser. `./vigie.sh --menu` ajoute Vigie au menu des applications. Vigie propose ses mises à jour comme ailleurs ; PySide6 se met à jour avec `pkg`.

## Code

| Fichier | Rôle |
| --- | --- |
| `vigie/api.py` | Requêtes, connexion, limites de débit |
| `vigie/oauth.py` | Connexion par le navigateur (OAuth 2.0) |
| `vigie/fenetre.py` | Fenêtre principale : état, ouverture et fermeture |
| `vigie/disposition.py` | Menus, barres, panneaux, thème et réglages de la fenêtre |
| `vigie/flux.py` | Arrivée des modifications, scores et liste |
| `vigie/lecture.py` | Diff affiché, diffs d'avance et onglets |
| `vigie/gestes.py` | Actions demandées par l'opérateur |
| `vigie/nettoyage.py` | Fenêtre de nettoyage après un blocage |
| `vigie/veille.py` | Notifications et suivis dans la fenêtre |
| `vigie/assistance.py` | Compte, aide, nouveautés et mises à jour |
| `vigie/actions.py` | Révocation, annulation et messages |
| `vigie/moderation.py` | Suppression, blocage et signalement |
| `Vigie.pyw` | Démarrage : installation des composants et fenêtre d'avancement |
| `vigie.sh` | Lancement sous Linux et FreeBSD, et ajout au menu |
| `vigie/plantage.py` | Rapport de plantage, sans copie de la mémoire |
| `vigie/nouveautes.py` | Journal des versions montré dans Vigie |
| `vigie/actes.py` | Panneau « Mes actions » |
| `vigie/maj.py` | Mises à jour depuis GitHub |
| `vigie/systeme.py` | Différences entre systèmes : noms des touches |
| `vigie/bureau.py` | Entrée du menu des applications, sous Linux |
| `vigie/coffre.py` | Secrets dans le coffre du système |
| `vigie/source.py` | Questions posées à l'API |
| `vigie/panneaux.py`, `vigie/volet.py` | Panneaux déplaçables et leur contenu |
| `vigie/accueil.py`, `vigie/poire.svg` | Page d'attente et son image |
| `vigie/journal.py`, `vigie/console.py` | Activité en arrière-plan et son affichage |
| `vigie/direct.py` | Sources en temps réel |
| `vigie/attente.py` | File des modifications à examiner |
| `vigie/filtres.py` | Ce que la liste montre, et profils de filtres |
| `vigie/mots.py` | Recherche des mots surveillés |
| `vigie/rendu.py` | Page simplifiée pour l'aperçu |
| `vigie/commandes.py` | Commandes communes aux menus et à la barre d'icônes |
| `vigie/genres.py` | Types de contribution et de contributeur |
| `vigie/balises.py` | Balises montrées au-dessus du diff, et leur nom en français |
| `vigie/risque.py` | Calcul du score |
| `vigie/droits.py` | Choix entre révocation et annulation |
| `vigie/diff.py` | Lecture et affichage des diffs |
| `vigie/outils.py` | Aperçu d'un message, filtres et suivis |
| `vigie/suivis.py` | Comptes et pages suivis ou masqués |
| `installateur/` | Fabrication des installateurs, lancée par GitHub à chaque version |
| `vigie/preferences.py` | Fenêtre de configuration |
| `vigie/styles.py`, `vigie/theme.py` | Styles, accents et couleurs du diff ; feuille de style |
| `vigie/apercu_style.py` | Aperçu de la page Apparence |
| `vigie/raccourcis.py`, `vigie/seuils.py` | Touches et seuils choisis par l'opérateur |
| `vigie/echange.py` | Export et import de la configuration |
| `vigie/messages.py`, `vigie/configuration.py` | Messages de l'opérateur et leur page |
| `vigie/dialogues.py` | Fenêtre d'authentification et autres dialogues |
| `vigie/fenetre.py`, `liste.py`, `composants.py`, `icones.py`, `taches.py` | Interface |
| `vigie/demo.py` | Données de démonstration |

Tests : `pip install pytest`, puis `python -m pytest`.
