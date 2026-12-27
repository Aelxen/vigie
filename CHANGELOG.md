# Journal des versions

Numérotation : 1.0.1 pour des corrections, 1.1.0 pour de nouvelles fonctions, 2.0.0 pour un changement qui modifie les habitudes ou les réglages.

## 1.21.0

- **Action ratée, impossible à manquer** : si une révocation, une suppression, une protection, un blocage, un renvoi au brouillon ou un message ne passe pas, une grande fenêtre le dit, avec la raison. « Revoir la modification » la remet à l'écran. Plusieurs échecs à la suite tiennent dans une seule fenêtre.

## 1.20.2

- **Mises à jour, l'avancement** : pendant le téléchargement, Vigie écrit combien de Mo sont arrivés, « 12 Mo sur 32 » par exemple, puis annonce l'installation.
- **Sécurité** : les infobulles montrent maintenant tel quel un titre ou un résumé qui contient du code. Mets Vigie à jour si tu te sers du mode « Traiter les demandes ».

## 1.20.1

- **Déconnexion** : « Se déconnecter » et « Changer de compte ou de mode » ferment la fenêtre et reviennent à l'écran de connexion de l'ouverture, où se choisit aussi le mode « Traiter les demandes (admins) ».
- **Demandes à traiter, la bonne section** : un double-clic sur une demande ouvrait le haut de la page de Wikipédia, faute d'attendre que sa section soit connue. Vigie l'attend maintenant, tient compte des titres présents deux fois, et ouvre aussi les demandes de déblocage à leur section.
- **Masquer une demande** : « Masquer », la touche M ou un clic droit la retirent de toutes les listes, même après un redémarrage. L'onglet « Masquées » la garde, avec « Réafficher ». Rien ne change sur Wikipédia.
- **Renommages retirés du mode admin** : ils ne demandent pas toujours un administrateur, et ne sont donc plus dans la liste.
- **Mode bêta** : « bêta » accompagne « Traiter les demandes » sur l'écran de connexion et dans sa fenêtre, car ce mode est encore en cours de mise au point.

## 1.20.0

- **Traiter les demandes (admins)** : l'écran de connexion propose un second mode, réservé aux administrateurs. Il réunit dans une liste les suppressions immédiates, le vandalisme en cours, les protections, les restaurations, les renommages et les autres demandes, avec leur motif et l'historique de la page. Ce mode est en lecture seule pour l'instant. « Changer de mode », dans le menu de ton compte, revient à l'écran de connexion.
- **Mode Essai bien visible** : un bandeau reste en haut de la fenêtre tant que rien n'est publié, avec un bouton pour passer en mode Réel.
- **Touches épinglées** : dans l'aide (F1), l'épingle à côté d'une touche la garde écrite en bas de la fenêtre. Un clic dessus fait l'action.
- **Page « Apparence » dans la configuration** : elle réunit tout ce qui touche à l'aspect de Vigie, avec un aperçu qui suit tes choix. Rien ne change avant « Enregistrer ».
- **Nouveaux styles** : Papier (clair et chaud), Nuit (noir complet, pour les écrans OLED) et Contraste élevé, en clair ou en sombre. Le bouton lune et soleil passe de ton style clair à ton style sombre.
- **Couleur d'accent** : bleu, turquoise, vert, violet ou rose, pour les boutons actifs et la sélection. Les couleurs du risque ne changent pas.
- **Couleurs du diff** : celles de Vigie, celles de Wikipédia, ou une version pour daltoniens, en orange et bleu francs, où les retraits sont aussi barrés et les ajouts soulignés.
- **Texte du diff** : sa taille, de 85 à 150 %, et sa police, à empattements ou à chasse fixe, se règlent sans toucher au reste.
- **Liste compacte** : une seule ligne par modification, pour en voir deux fois plus. Le survol donne le compte et le nombre d'octets.

## 1.19.0

- **Mots à surveiller** : donne ta liste dans Configuration > Mots. Vigie les surligne quand une modification les ajoute, et relève son score, de 20 points au départ. Majuscules et accents ne comptent pas, et une étoile remplace la suite : « vend* » trouve « vendeur ».
- **Pages à ne plus proposer** : un clic droit sur une ligne, ou le menu Page, masque une page comme on masque déjà un compte. Configuration > Masqués réunit les deux listes, avec un bouton pour les bacs à sable. L'étoile y marche aussi.
- **Profils de filtres** : dans « Filtres », donne un nom à tes choix, « Nouvelles pages » par exemple. Un bouton au-dessus de la liste les remet en un clic ; un second clic revient aux filtres d'origine.
- **Linux sur ARM** : des fichiers `.deb`, `.rpm` et AppImage pour les Raspberry Pi et les portables ARM, en 64 bits. Ils demandent un système récent : Raspberry Pi OS 13, Debian 13 ou Ubuntu 24.04 au moins.
- **FreeBSD** : Vigie se lance depuis son code, avec les paquets du système. Le guide donne les commandes.
- **Copie lancée depuis le code** : elle demande maintenant PySide6 6.9. Avec la 6.8, garder un onglet pouvait fermer Vigie.
- **Moins d'étiquettes au-dessus du diff** : les balises de Wikipédia y sont en français, et celles qui répètent la même chose sont réunies. « ios app edit », « mobile app edit » et « mobile edit » deviennent « Application iPhone ». Celles qui ne disent que l'éditeur utilisé sont cachées ; le survol du résumé les donne toutes.
- **Messages qui s'effacent seuls** : les messages en bas du diff, erreurs comprises, disparaissent après 15 secondes au plus. La souris posée dessus les retient. Les actions manquées restent dans « Mes actions ».
- **Moins d'attente entre deux modifications** : un diff déjà en train de se charger d'avance n'est plus redemandé depuis le début quand tu y arrives, et l'aperçu des nouvelles pages est aussi préparé d'avance. Vigie continue de préparer la suite pendant cinq minutes sur une même modification, au lieu de deux.

## 1.18.0

- **Lecture seule sans le statut d'autopatrouillé** : Vigie n'agit que pour les autopatrouillés, les révocateurs, les administrateurs et les robots. Les autres comptes peuvent tout consulter ; les actions sont grisées, et Vigie explique pourquoi.
- **Révoquer avec un motif, sans message** (M) : le motif va dans le résumé, et rien n'est déposé sur la discussion du compte. « Motif » montre aussi un champ sous le diff pour écrire le tien : remplis-le, puis clique sur « Révoquer avec ce motif » ou appuie sur Entrée. Une option de Configuration > Général garde ce champ toujours affiché. Pour prévenir le compte, choisis un message avec « Message » (L) avant de révoquer.
- **« Message » et « Accueillir » dans la barre du haut** : toutes les actions y sont désormais. Le panneau « Agir », qui faisait double emploi, est fermé dans la disposition d'origine. Si tu as déjà la tienne, sa croix le ferme ; Affichage > Panneaux le remontre. Le survol de « Révoquer » dit pourquoi un retour est impossible, celui d'« Avertir » quel message partira.
- **Fenêtre étroite** : la colonne de droite ne couvre plus le bord du diff.
- **Barre sous le diff allégée** : elle garde « Masquer ce compte », « Relue » et « Suivante ». Précédente, Diff, Article et Historique sont dans la barre du haut.
- **Infobulles partout** : le survol de chaque bouton dit ce qu'il fait.
- **« Versions » devient « Historique »** : c'est bien l'historique de la page.
- **Messages de Vigie à cacher** : dans Configuration > Messages, « Ne plus proposer » retire un message ou un motif fourni que tu n'utilises pas.
- **Filtres plus précis** : coche les comptes à montrer (temporaires, non autoconfirmés, autoconfirmés, autopatrouillés, robots), fixe un maximum de contributions, et affiche les nouvelles pages avec le reste, seules, ou pas du tout. Tes anciens filtres sont repris.
- **Masquer un compte pour de bon** : « Masquer ce compte », sous le diff, vaut même après la fermeture. La liste se modifie dans Configuration > Comptes masqués.
- **Une ligne par modification** : une option sépare les modifications qu'un même compte fait à la suite. Avant de révoquer, Vigie dit combien seront enlevées et propose d'annuler seulement celle affichée.
- **Aperçu de la page** : à côté de « Côte à côte » et « Unifié », il montre la page mise en forme. Il s'ouvre d'office pour une nouvelle page. V passe d'une vue à l'autre.
- **Liste plus lisible** : les nouvelles pages et les révocations ont un fond léger et un mot qui les nomme. L'espace de noms n'a plus d'icône ni d'étiquette : le titre suffit. Les octets ajoutés sont en vert, les octets retirés en rouge, et en gras à partir de 1 000. Le fond se retire dans la configuration.
- **Longues séries** : l'étiquette dit « 30 modifications d'affilée ou plus » quand Vigie n'a pas pu lire le début, et une question te prévient avant de tout révoquer.
- **« Tes actions » devient « Mes actions »** : dans le panneau et dans le menu. Les simples corrections de tes propres modifications n'y figurent plus parmi tes révocations.
- **Configuration** (Ctrl+,) : la fenêtre a maintenant six pages. « Général » réunit le thème, la source du flux, l'aperçu, les notifications et la page d'attente. Rien ne change avant « Enregistrer », et « Réglages d'origine » remet la page affichée comme au premier jour.
- **Tes seuils** : tu choisis à partir de quel score une modification passe en risque moyen ou élevé, quelles pages sont cochées d'avance après un blocage, et quand Vigie propose de protéger une page.
- **Tes raccourcis** : toutes les touches d'action peuvent être changées ou retirées. Les boutons, les menus et l'aide montrent les tiennes.
- **Exporter et importer** : un fichier emporte tes réglages, tes messages et, si tu veux, tes suivis, vers un autre ordinateur ou un collègue. Il ne contient ni nom de compte, ni mot de passe.
- **Taille de l'interface** : de 90 à 125 %, à la prochaine ouverture.
- **Mode Essai à chaque ouverture** : une option pour ne jamais commencer en mode Réel sans le vouloir.

## 1.17.0

- **macOS** : Vigie existe pour Mac, à partir de macOS 14, dans un seul fichier pour les puces Apple et Intel. Ouvre `Vigie-1.17.0-macos.dmg`, puis glisse Vigie dans Applications. Elle se met ensuite à jour elle-même.
- **Première ouverture sur un Mac** : Vigie n'est pas signée auprès d'Apple, et macOS la bloque d'abord. Va dans Réglages Système > Confidentialité et sécurité, puis clique sur « Ouvrir quand même ».
- **Touches sur un Mac** : Commande (⌘) remplace Ctrl. Les autres touches ne changent pas.

## 1.16.0

- **AppImage** : Vigie existe aussi en un seul fichier, `Vigie-x86_64.AppImage`, pour Arch, Manjaro et la plupart des autres distributions Linux depuis 2022. Il n'y a rien à installer : rends le fichier exécutable, puis ouvre-le. S'il ne s'ouvre pas, installe le paquet `fuse3`. Vigie le met à jour elle-même, sans mot de passe d'administrateur.
- **Menu des applications** : avec l'AppImage, le menu Vigie > « Ajouter au menu des applications » la range parmi tes autres logiciels.
- **openSUSE** : le paquet `.rpm` s'y installe désormais, et Vigie le met à jour avec `zypper`.

## 1.15.0

- **Nettoyer après un blocage** : quand tu bloques un compte, Vigie montre ses modifications encore en place, avec leur score et leur diff. Tu coches les pages à nettoyer, et Vigie les révoque ou les annule une par une. Celles au score élevé sont déjà cochées. Une page modifiée entre-temps n'est pas touchée.
- **Pages créées par ce compte** : elles sont listées à part, et « Examiner » ouvre chacune dans un onglet, où tu peux la supprimer ou demander sa suppression.
- **Sans bloquer** : la même fenêtre s'ouvre par le menu Contributeur > « Nettoyer ses modifications… ». Chaque action apparaît dans « Tes actions » et peut y être annulée.

## 1.14.0

- **Un autre patrouilleur est passé** : si quelqu'un annule la modification que tu examines, ou change la page, Vigie dit qui juste au-dessus du diff, et retire les actions devenues inutiles. À l'ouverture d'un diff, une étiquette signale aussi un retour fait sur la page dans les dix dernières minutes.
- **Trois diffs d'avance** : Vigie prépare les trois modifications suivantes au lieu d'une, pour enchaîner avec Espace sans attendre. Elle les demande une par une, et s'arrête si tu ne changes pas de modification pendant deux minutes. Sans connexion, un seul diff est préparé.
- **Code** : la fenêtre principale est répartie en plusieurs fichiers, plus faciles à corriger.

## 1.13.0

- **Annuler une révocation faite par erreur** : dans « Tes actions », le bouton « Annuler » remet en place la modification que tu as révoquée ou annulée. Ctrl+Z fait de même pour la dernière. Vigie demande confirmation, et ne publie rien si quelqu'un a modifié la page depuis.
- **Message envoyé par erreur** : si la révocation était accompagnée d'un message, Vigie propose de le retirer aussi, tant que personne n'a écrit à la suite.

## 1.12.0

- **Colonne de droite allégée** : toutes les actions sont réunies dans le panneau « Agir », deux par rang, et seules les actions possibles s'affichent. Le panneau « Compte » ne garde que les informations sur le contributeur. Le nom d'un panneau empilé n'est plus écrit deux fois. Les touches ne changent pas.
- **Renvoi au brouillon** (Maj+B) : proposé seulement quand la modification affichée crée la page.
- **Aide** (F1) : la fenêtre tient toujours à l'écran, et son contenu défile.
- **En-tête de la fenêtre** : un double-clic sur la zone vide à côté des menus agrandit ou réduit la fenêtre, et un glisser la déplace. Sous Ubuntu, la barre de titre ne réagissait pas toujours au double-clic.

## 1.11.0

- **Nouveautés dans Vigie** : après une mise à jour, une fenêtre montre une seule fois ce qui a changé depuis ta version précédente. Le journal complet est dans Aide > « Nouveautés… ».

## 1.10.0

- **Panneau « Tes actions »** : tes révocations, avertissements, blocages et autres actions, échecs compris, restent visibles sous la liste. À l'ouverture, il montre déjà tes dernières annulations sur frwiki. Un clic ouvre le diff ou la page. Il remplace la fenêtre du journal (Ctrl+J).
- **Contributeur annulé récemment** : une icône rouge dans la liste et une étiquette dans le panneau « Compte » signalent un compte dont des modifications ont été annulées dans les dernières 24 heures.
- **Notifications** : Vigie t'avertit d'une notification ou d'un message sur ta page de discussion. Menu Vigie > « Prévenir des notifications » pour l'arrêter. Avec un mot de passe de robot, coche « Afficher mes notifications » ; sinon, seuls les messages sur ta page de discussion sont signalés.

## 1.9.1

- **Renvoi au brouillon** (Maj+B) : l'article va maintenant dans « Utilisateur:Créateur/Brouillon/Titre », et non plus dans « Utilisateur:Créateur/Titre ».

## 1.9.0

- **Protection proposée au bon moment** : quand les modifications d'au moins trois comptes ont été annulées en cinq jours, le panneau « Agir » l'indique et propose de protéger la page, ou d'en demander la protection avec ce constat. Rien n'apparaît si la page est déjà protégée.
- **Filtres anti-abus** : le panneau « Compte » montre les filtres que le compte a déclenchés en 90 jours, y compris pour ses tentatives bloquées, qui ne sont dans aucun historique. Un clic ouvre l'entrée du journal sur frwiki.

## 1.8.1

- Le bouton « Se connecter avec le navigateur » est grisé tant que Wikimedia n'a pas validé la connexion OAuth de Vigie. Connecte-toi avec ton mot de passe, comme avant.

## 1.8.0

- **Protéger une page** : Maj+P, ou l'icône en forme de cadenas, avec les niveaux, durées et motifs de frwiki. Vigie montre la protection en place, que tu peux aussi modifier ou retirer. Si la page a été supprimée, c'est sa création qui est protégée.
- **Demander une protection** : sans le droit de protéger, Maj+P inscrit la page sur Wikipédia:Demande de protection de page.
- **Connexion par le navigateur (OAuth)** : Vigie ne voit pas ton mot de passe. Tant que Wikimedia n'a pas validé l'application, seul le compte qui l'a enregistrée peut s'en servir. Les autres connexions ne changent pas.
- Avec un mot de passe de robot, coche « Protéger et déprotéger des pages » pour te servir de Maj+P comme administrateur.

## 1.7.1

- **Mise à jour sous Debian, Ubuntu et Mint** : elle échouait toujours depuis la 1.6.0, à cause d'une option que `apt-get` ne connaît pas. Depuis une version 1.6.0 à 1.6.4, installe celle-ci à la main avec `sudo apt install ./vigie_1.7.1_amd64.deb`.
- Si une installation échoue sous Linux, Vigie donne la commande à lancer soi-même.
- **Plantages sans fuite** : le système ne copie plus la mémoire de Vigie quand elle plante. Ces copies (`.crash` sous Ubuntu, `.dmp` sous Windows) pouvaient contenir le mot de passe et la session. Si tu en as gardé d'une version plus ancienne, supprime-les et ne les partage pas.
- **Rapport lisible** : après un plantage, Vigie propose un court rapport en texte, sans compte, mot de passe ni chemin personnel. Tu le relis, puis tu peux ouvrir un ticket prérempli. Il est aussi dans Aide > « Signaler un problème… ».

## 1.6.4

- Fermer Vigie après avoir ouvert une boîte de dialogue ne peut plus la faire planter.
- Vigie se ferme tout de suite. Elle attendait la fin des requêtes en cours, jusqu'à 30 secondes, et pouvait planter ensuite. Une publication déjà lancée va toujours à son terme.
- La fenêtre principale s'ouvre sans attendre la recherche de mise à jour.

## 1.6.3

- Correction d'un plantage qui pouvait survenir au changement de fenêtre, après avoir ouvert puis fermé une boîte de dialogue.

## 1.6.2

- En thème sombre, les annonces, les infobulles et la notification de mise à jour ne sont plus blanches. Les cases à cocher suivent aussi le thème.

## 1.6.1

- Les noms des boutons suivent les droits du compte dès la connexion. Sans le droit de bloquer, supprimer ou révoquer, « Signaler », « Demander la suppression » et « Annuler » s'affichent même quand aucune modification n'est ouverte.

## 1.6.0

- **Vider la liste** : « Vider », en haut de la liste, retire d'un coup tout ce qu'elle montre. « Annuler » le remet. Les onglets restent ouverts. La commande est aussi dans le menu File.
- **Fedora** : un paquet `.rpm` est publié avec chaque version. Il s'installe avec `dnf`, et Vigie le met à jour elle-même.
- `vigie --diagnostic` dit si Wikipédia et GitHub sont joignables, sans ouvrir de fenêtre.

## 1.5.1

- Version sans nouveauté, publiée pour essayer la mise à jour automatique depuis la 1.5.0.

## 1.5.0

- **Mise à jour automatique partout** : si tu l'acceptes, Vigie télécharge la nouvelle version, vérifie le fichier, l'installe et se rouvre. Cela ne marchait que pour les copies faites avec `git clone` ; les versions installées et les copies en zip renvoyaient vers GitHub.
- Sous Linux, le système demande le mot de passe d'administrateur pour installer le paquet.
- Si l'installation échoue, « Télécharger à la main » ouvre la page des versions.

Depuis une version installée 1.4.0 ou plus ancienne, télécharge celle-ci à la main une dernière fois.

## 1.4.0

- **Page d'attente** : quand rien n'est ouvert, une poire machiavélique rappelle que « Les poires vaincront ». Le bouton « Personnaliser » permet de changer l'image et la phrase, ou de les masquer.

## 1.3.1

- Le bouton « Ignorer » disparaît des barres du haut et du bas. La touche I et le menu Contributeur restent.

## 1.3.0

- **Marquer comme relue** (K), en haut et en bas de la fenêtre. Avec le droit de relire, la modification est aussi marquée sur frwiki pour les autres patrouilleurs. Sinon, elle est lue dans Vigie seulement.
- **Noms sous les icônes** de la barre du haut. Affichage > « Noms sous les icônes » permet de les masquer.
- Dans la barre du bas, les boutons se replient un par un quand la place manque, au lieu de tous perdre leur nom.
- Les noms de compte sont entre guillemets dans les questions et les bilans, pour ne pas être pris pour une commande.

## 1.2.0

- **Renvoyer au brouillon** (Maj+B) : un article devient une sous-page de son créateur, sauf si c'est un compte temporaire. Sans le droit d'effacer la redirection, Vigie peut demander sa suppression.
- Les panneaux placés côte à côte ne se recouvrent plus et ne coupent plus leur contenu. La barre de la console se replie si la place manque.
- README illustré, et guide complet dans `docs/guide.md`.

## 1.1.0

- **Panneaux séparés** : la colonne de droite devient cinq panneaux, Score, Agir, Compte, Contributions et Versions.
- **Panneaux déplaçables**, avec la liste et la console : glisse-les par leur barre de titre, empile-les en onglets, détache-les sur un autre écran ou masque-les.
- Menu **Affichage > Panneaux** pour les remontrer ou revenir à la disposition d'origine.
- La disposition, la taille et la position de la fenêtre sont gardées d'une ouverture à l'autre.

## 1.0.0

### Nouveautés

- **Installateurs** pour Windows et pour Debian, Ubuntu et Mint, avec Python inclus.
- **Contributions récentes** du compte dans le volet de droite, avec celles déjà annulées. Un clic en ouvre une dans un onglet.
- **Aperçu des messages** tels que frwiki les affichera, avec une alerte si un modèle n'existe pas.
- **Avertir sans révoquer** (L).
- **Accueillir un nouveau compte** (N), avec le message de frwiki ou le tien.
- **Suivre un compte ou une page** (Maj+U, Maj+A, Ctrl+L) : leurs modifications passent en haut de la liste.
- **Journal de tes actions** depuis l'ouverture (Ctrl+J).

### Corrections

- Les boutons « Supprimer la page » et « Bloquer » du volet ne réagissaient pas au clic ; seules les touches S et B marchaient.

## 0.14

- Fenêtre de configuration : messages et motifs personnels, à côté de ceux fournis par Vigie.

## 0.13

- Bouton « + » pour ouvrir la modification suivante dans un onglet.

## 0.12

- Compatibilité avec Linux.

## 0.11

- Onglets, pages supprimées retirées de la liste, actualisation complète avec F5.
