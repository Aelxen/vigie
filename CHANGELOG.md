# Journal des versions

Numérotation des versions : 1.0.1 pour les corrections, 1.1.0 pour l'ajout de fonctionnalités et 2.0.0 pour les changements majeurs susceptibles de modifier les habitudes d'utilisation ou la configuration.

## 1.22.0

- Ajout de la balise « Vigie » sur les actions publiées depuis Vigie : révocations, messages, suppressions, blocages, protections, renvois au brouillon et relectures. Elle permet de les retrouver dans les modifications récentes, les historiques et les journaux. Si la balise n'est pas disponible sur Wikipédia, l'action est publiée normalement, sans balise.

## 1.21.0

- Ajout d'une fenêtre signalant les échecs de révocation, de suppression, de protection, de blocage, de renvoi au brouillon ou d'envoi de messages. Le motif de l'échec est indiqué et le bouton « Revoir la modification » permet de revenir au diff concerné. Les échecs successifs sont regroupés dans une même fenêtre.
- Le journal des versions est désormais relu sur GitHub à chaque ouverture de « Nouveautés… ». Les corrections apportées à son texte n'attendent plus la version suivante.
- Correction de l'erreur « Accès refusé » lors de l'installation ou de la mise à jour sous Windows. Si le dossier de Vigie n'est pas accessible en écriture, comme `Program Files`, l'installation se poursuit dans le dossier de l'utilisateur. Les réglages sont conservés. L'ancien dossier peut ensuite être supprimé manuellement.

## 1.20.2

- Affichage de la progression du téléchargement des mises à jour en Mo, puis de l'état de l'installation.
- Correction d'un problème de sécurité lié à l'interprétation du contenu des infobulles. La mise à jour est recommandée aux utilisateurs du mode « Traiter les demandes ».

## 1.20.1

- Les options « Se déconnecter » et « Changer de compte ou de mode » permettent désormais de revenir à l'écran de connexion sans relancer Vigie.
- Correction de l'ouverture des demandes sur Wikipédia. Un double-clic redirige désormais vers la section correspondante, y compris pour les demandes de déblocage et les sections portant le même titre.
- Possibilité de masquer une demande à l'aide du bouton « Masquer », de la touche M ou du menu contextuel. Les demandes masquées sont conservées dans un onglet dédié et peuvent être réaffichées. Cette action est uniquement locale.
- Retrait des demandes de renommage du mode administrateur, leur traitement ne nécessitant pas systématiquement les outils d'administration.
- Le mode « Traiter les demandes » est désormais identifié comme étant en bêta.

## 1.20.0

- Ajout d'un mode « Traiter les demandes », accessible depuis l'écran de connexion et réservé aux administrateurs. Il centralise les demandes de suppression immédiate, de protection, de restauration, de renommage, les signalements de vandalisme et les autres demandes. Ce mode est pour l'instant en lecture seule.
- Ajout d'un bandeau indiquant que Vigie fonctionne en mode Essai, avec un bouton permettant de passer en mode Réel.
- Possibilité d'épingler des raccourcis depuis la fenêtre d'aide (F1). Ceux-ci restent accessibles en bas de la fenêtre.
- Ajout d'une rubrique « Apparence » dans la configuration, avec un aperçu des changements avant leur enregistrement.
- Ajout des thèmes Papier, Nuit (adapté aux écrans OLED) et Contraste élevé. Le bouton de changement de thème utilise les styles clair et sombre sélectionnés dans la configuration.
- Possibilité de personnaliser la couleur d'accent de l'interface : bleu, turquoise, vert, violet ou rose.
- Ajout de plusieurs jeux de couleurs pour les diffs : Vigie, Wikipédia et un mode adapté aux personnes daltoniennes. Dans ce dernier, les retraits sont également barrés et les ajouts soulignés.
- La taille du texte des diffs peut être réglée entre 85 et 150 %. Il est également possible de modifier sa police indépendamment du reste de l'interface.
- Ajout d'un mode d'affichage compact de la liste des modifications. Les informations complémentaires restent accessibles au survol.

## 1.19.0

- Ajout d'une liste de mots à surveiller dans Configuration > Mots. Les mots ajoutés lors d'une modification sont surlignés et augmentent son score de risque (20 points par défaut). La recherche ne tient pas compte des majuscules ni des accents et accepte le caractère générique `*`.
- Possibilité de masquer des pages depuis le menu contextuel ou le menu Page. Les comptes et les pages masqués sont regroupés dans Configuration > Masqués, qui comprend également une option pour les bacs à sable. Le caractère générique `*` est accepté.
- Ajout de profils de filtres personnalisés. Ils peuvent être enregistrés et activés depuis la liste des modifications. Un second clic sur le profil rétablit les filtres précédents.
- Prise en charge de Linux sur ARM64, avec des paquets `.deb`, `.rpm` et AppImage. Ces versions nécessitent notamment Raspberry Pi OS 13, Debian 13 ou Ubuntu 24.04 au minimum.
- Prise en charge de FreeBSD en lançant Vigie depuis le code source. Les instructions sont disponibles dans le guide.
- PySide6 6.9 est désormais requis pour lancer Vigie depuis le code source. La version 6.8 pouvait provoquer un plantage lors de la conservation d'un onglet.
- Traduction et regroupement des balises MediaWiki affichées au-dessus du diff. Les balises redondantes ou indiquant uniquement l'éditeur utilisé ne sont plus affichées individuellement. La liste complète reste accessible au survol du résumé.
- Les messages affichés sous le diff disparaissent automatiquement après 15 secondes au maximum, sauf lorsque la souris les survole. Les échecs restent consultables dans « Mes actions ».
- Amélioration du préchargement des diffs et des aperçus de nouvelles pages. Une requête déjà en cours n'est plus relancée inutilement. Le préchargement se poursuit pendant cinq minutes d'inactivité, contre deux auparavant.

## 1.18.0

- Les comptes ne disposant pas du statut d'autopatrouillé, de révocateur, d'administrateur ou de robot peuvent désormais utiliser Vigie en lecture seule.
- Possibilité de révoquer avec un motif sans déposer de message sur la page de discussion du contributeur (M). Un champ permet de saisir un motif personnalisé et peut être affiché en permanence depuis Configuration > Général. Pour accompagner la révocation d'un message, utiliser « Message » (L).
- Déplacement des boutons « Message » et « Accueillir » dans la barre d'outils supérieure. Le panneau « Agir » est désormais masqué par défaut, mais reste accessible depuis Affichage > Panneaux. Les infobulles des boutons « Révoquer » et « Avertir » apportent également davantage de précisions.
- Correction du chevauchement de la colonne de droite avec le diff lorsque la fenêtre est trop étroite.
- Réorganisation de la barre située sous le diff. Seuls les boutons « Masquer ce compte », « Relue » et « Suivante » y sont conservés. Les autres sont accessibles depuis la barre supérieure.
- Ajout d'infobulles sur l'ensemble des boutons.
- Le panneau « Versions » est renommé « Historique ».
- Possibilité de masquer les messages et motifs fournis par défaut dans Configuration > Messages.
- Ajout de filtres selon le statut des comptes, leur nombre de contributions et la création de nouvelles pages. Les anciens réglages sont conservés.
- Les comptes masqués le restent désormais après le redémarrage de Vigie. La liste est modifiable dans Configuration > Comptes masqués.
- Possibilité d'afficher séparément les modifications successives d'un même compte. Avant une révocation, Vigie indique le nombre de modifications concernées et propose, si nécessaire, de n'annuler que celle affichée.
- Ajout d'un aperçu de la page, en complément des vues « Côte à côte » et « Unifié ». Il est affiché par défaut pour les nouvelles pages. La touche V permet de changer de vue.
- Modification de l'affichage de la liste : les créations de pages et les révocations sont plus facilement identifiables. Les ajouts d'octets apparaissent en vert et les retraits en rouge, avec un affichage en gras à partir de 1 000 octets. Les icônes et étiquettes des espaces de noms ont été retirées. La coloration du fond reste désactivable.
- Ajout d'un avertissement avant la révocation d'une série d'au moins 30 modifications lorsque Vigie n'a pas pu en déterminer le début.
- Le panneau « Tes actions » est renommé « Mes actions ». Les corrections de ses propres modifications ne sont plus comptabilisées comme des révocations.
- Réorganisation de la fenêtre de configuration (Ctrl+,) en six rubriques. Les changements ne sont appliqués qu'après enregistrement. Chaque rubrique peut être réinitialisée indépendamment.
- Possibilité de personnaliser les seuils de risque, les critères de sélection des pages à nettoyer après un blocage et les conditions de suggestion d'une protection.
- Les raccourcis clavier sont désormais entièrement personnalisables. Les menus, boutons et fenêtres d'aide tiennent compte de ces changements.
- Ajout de l'importation et de l'exportation des réglages, des messages et, facultativement, des suivis. Les identifiants de connexion ne sont pas exportés.
- Possibilité de régler la taille de l'interface entre 90 et 125 %. Le changement nécessite un redémarrage.
- Ajout d'une option permettant de démarrer systématiquement en mode Essai.

## 1.17.0

- Prise en charge de macOS à partir de la version 14, sur les Mac équipés de processeurs Intel ou Apple Silicon. L'installation se fait à partir du fichier `Vigie-1.17.0-macos.dmg`. Les mises à jour automatiques sont également prises en charge.
- Vigie n'étant pas signée auprès d'Apple, il peut être nécessaire d'autoriser sa première ouverture depuis Réglages Système > Confidentialité et sécurité, puis « Ouvrir quand même ».
- Sous macOS, la touche Commande (⌘) remplace Ctrl dans les raccourcis clavier.

## 1.16.0

- Distribution de Vigie au format AppImage (`Vigie-x86_64.AppImage`), notamment pour Arch Linux, Manjaro et la plupart des distributions Linux depuis 2022. Le fichier doit être rendu exécutable. Si nécessaire, installer le paquet `fuse3`. Les mises à jour ne nécessitent pas de droits d'administration.
- Possibilité d'intégrer l'AppImage au menu des applications depuis Vigie > « Ajouter au menu des applications ».
- Prise en charge d'openSUSE avec les paquets `.rpm` et les mises à jour via `zypper`.

## 1.15.0

- Ajout d'un outil de nettoyage des contributions après un blocage. Vigie affiche les modifications encore présentes, leur score et leur diff. Les pages peuvent être sélectionnées individuellement avant de procéder aux révocations ou aux annulations. Celles présentant un score élevé sont présélectionnées. Les pages modifiées entre-temps ne sont pas touchées.
- Les pages créées par le compte sont affichées séparément et peuvent être examinées dans un onglet avant leur suppression ou une demande de suppression.
- L'outil est également accessible sans bloquer le compte, depuis Contributeur > « Nettoyer ses modifications… ». Les actions sont enregistrées dans « Tes actions » et peuvent y être annulées.

## 1.14.0

- Vigie indique désormais lorsqu'un autre contributeur est intervenu sur la page pendant l'examen d'une modification. Les actions devenues inutiles sont retirées. Les révocations effectuées dans les dix dernières minutes sont également signalées à l'ouverture du diff.
- Préchargement des trois diffs suivants au lieu d'un seul. Les requêtes sont effectuées successivement et le préchargement s'arrête après deux minutes d'inactivité. Sans connexion, un seul diff est préparé.
- Réorganisation du code source de la fenêtre principale afin d'en faciliter la maintenance.

## 1.13.0

- Possibilité d'annuler une révocation ou une annulation depuis le panneau « Tes actions ». Le raccourci Ctrl+Z permet d'annuler la dernière action. Une confirmation est demandée et aucune modification n'est publiée si la page a été modifiée entre-temps.
- Lorsqu'un message a été déposé sur la page de discussion du contributeur à la suite d'une révocation, Vigie propose également de le retirer, à condition qu'aucun autre message n'ait été ajouté à sa suite.

## 1.12.0

- Réorganisation de la colonne de droite. Les actions sont regroupées dans le panneau « Agir », à raison de deux boutons par ligne. Seules les actions disponibles sont affichées. Le panneau « Compte » est désormais consacré aux informations sur le contributeur.
- Correction de l'affichage en double du titre des panneaux empilés.
- Le renvoi au brouillon (Maj+B) n'est proposé que pour les créations de pages.
- Correction de la taille de la fenêtre d'aide (F1), dont le contenu peut désormais défiler.
- Possibilité d'agrandir, de réduire ou de déplacer la fenêtre depuis la zone située à côté des menus. Cela corrige notamment un problème rencontré sous Ubuntu avec la barre de titre.

## 1.11.0

- Ajout d'une fenêtre présentant les nouveautés lors du premier lancement après une mise à jour. Le journal complet reste accessible depuis Aide > « Nouveautés… ».

## 1.10.0

- Ajout du panneau « Tes actions », qui remplace l'ancienne fenêtre du journal (Ctrl+J). Il reprend les révocations, avertissements, blocages et autres actions, y compris les échecs. Les dernières annulations effectuées sur Wikipédia sont également récupérées au démarrage. Un clic permet d'accéder au diff ou à la page concernée.
- Ajout d'un indicateur pour les comptes dont au moins une modification a été annulée au cours des dernières 24 heures.
- Prise en charge des notifications Wikipédia et des nouveaux messages sur la page de discussion. Cette fonctionnalité peut être désactivée depuis le menu Vigie. L'utilisation d'un mot de passe de robot nécessite l'autorisation « Afficher mes notifications » pour recevoir l'ensemble des notifications.

## 1.9.1

- Correction du chemin utilisé lors d'un renvoi au brouillon (Maj+B). La page est désormais déplacée vers `Utilisateur:Créateur/Brouillon/Titre` plutôt que `Utilisateur:Créateur/Titre`.

## 1.9.0

- Ajout d'une suggestion de protection lorsqu'une page a fait l'objet d'annulations concernant au moins trois comptes différents en cinq jours. Selon les droits de l'utilisateur, Vigie propose de protéger la page ou de déposer une demande de protection. Les pages déjà protégées ne sont pas concernées.
- Affichage des déclenchements de filtres antiabus des 90 derniers jours dans le panneau « Compte », y compris les tentatives de modification bloquées. Un clic permet de consulter l'entrée correspondante du journal sur Wikipédia.

## 1.8.1

- Désactivation temporaire du bouton de connexion par navigateur, dans l'attente de la validation de l'application OAuth par Wikimedia. La connexion par mot de passe reste disponible.

## 1.8.0

- Ajout de la protection des pages (Maj+P), avec les niveaux, durées et motifs utilisés sur Wikipédia en français. Les protections existantes peuvent être consultées, modifiées ou retirées. Pour les pages supprimées, la protection concerne leur création.
- Les utilisateurs ne disposant pas du droit de protection peuvent déposer une demande directement depuis Vigie.
- Ajout de la connexion OAuth par navigateur, sans transmission du mot de passe à Vigie. Dans l'attente de la validation par Wikimedia, cette méthode reste réservée au compte ayant enregistré l'application.
- Pour les connexions par mot de passe de robot, l'autorisation « Protéger et déprotéger des pages » est nécessaire pour utiliser les outils de protection.

## 1.7.1

- Correction des mises à jour sous Debian, Ubuntu et Linux Mint. Une option incompatible avec `apt-get` empêchait leur installation depuis la version 1.6.0.
- Les utilisateurs des versions 1.6.0 à 1.6.4 doivent installer cette version manuellement avec la commande `sudo apt install ./vigie_1.7.1_amd64.deb`.
- En cas d'échec d'une mise à jour sous Linux, Vigie indique la commande permettant de procéder à l'installation manuellement.
- Désactivation des vidages mémoire en cas de plantage. Les anciens fichiers `.crash` sous Ubuntu et `.dmp` sous Windows pouvaient contenir des informations de connexion. Il est recommandé de les supprimer et de ne pas les partager.
- Ajout d'un rapport de plantage ne contenant ni identifiants de connexion ni chemins personnels. Il peut être consulté avant l'ouverture d'un ticket et reste accessible depuis Aide > « Signaler un problème… ».

## 1.6.4

- Correction d'un plantage à la fermeture de Vigie après l'utilisation d'une boîte de dialogue.
- La fermeture du logiciel n'attend plus la fin des requêtes en cours, ce qui pouvait auparavant prendre jusqu'à 30 secondes et provoquer un plantage. Les publications déjà lancées sont toutefois menées à leur terme.
- La recherche de mises à jour ne retarde plus l'ouverture de la fenêtre principale.

## 1.6.3

- Correction d'un plantage pouvant survenir lors d'un changement de fenêtre après la fermeture d'une boîte de dialogue.

## 1.6.2

- Correction de l'affichage des annonces, des infobulles, des notifications de mise à jour et des cases à cocher en thème sombre.

## 1.6.1

- Les intitulés des boutons sont désormais adaptés aux droits du compte dès la connexion, même lorsqu'aucune modification n'est ouverte.

## 1.6.0

- Ajout d'un bouton permettant de vider la liste des modifications sans fermer les onglets ouverts. Cette action peut être annulée et est également accessible depuis le menu File.
- Prise en charge de Fedora avec la publication d'un paquet `.rpm` pour chaque version. Il s'installe avec `dnf` et Vigie assure ensuite ses mises à jour.
- Ajout de la commande `vigie --diagnostic`, qui vérifie l'accès à Wikipédia et à GitHub sans ouvrir de fenêtre.

## 1.5.1

- Version sans nouveauté, publiée pour tester la mise à jour automatique depuis la 1.5.0.

## 1.5.0

- Extension de la mise à jour automatique à toutes les installations. Après confirmation, Vigie télécharge la nouvelle version, vérifie le fichier, l'installe et redémarre. Cette fonctionnalité était jusqu'ici réservée aux copies obtenues avec `git clone`.
- Sous Linux, le mot de passe d'administrateur est demandé par le système pour installer le paquet.
- En cas d'échec de l'installation, le bouton « Télécharger à la main » ouvre la page des versions.
- Les versions installées 1.4.0 et antérieures doivent être mises à jour manuellement une dernière fois.

## 1.4.0

- Ajout d'une page d'attente, affichée lorsqu'aucune modification n'est ouverte : une poire machiavélique y rappelle que « Les poires vaincront ». Le bouton « Personnaliser » permet de modifier ou de masquer l'image et la phrase.

## 1.3.1

- Retrait du bouton « Ignorer » des barres supérieure et inférieure. La fonction reste accessible avec la touche I et depuis le menu Contributeur.

## 1.3.0

- Possibilité de marquer une modification comme relue (K). Si le compte dispose du droit de relecture, elle est également marquée sur Wikipédia pour les autres patrouilleurs. Dans le cas contraire, elle n'est marquée que dans Vigie.
- Ajout du nom des actions sous les icônes de la barre supérieure. Il peut être masqué depuis Affichage > « Noms sous les icônes ».
- Les boutons de la barre inférieure sont désormais réduits un par un lorsque la place manque, au lieu de perdre tous leur nom.
- Les noms de compte sont affichés entre guillemets dans les questions et les bilans, afin de ne pas être confondus avec une commande.

## 1.2.0

- Ajout du renvoi au brouillon (Maj+B). L'article est déplacé vers une sous-page de son créateur, sauf s'il s'agit d'un compte temporaire. Si le compte utilisé ne permet pas de supprimer la redirection, Vigie peut demander sa suppression.
- Correction du chevauchement des panneaux placés côte à côte et de leur contenu tronqué. La barre de la console est réduite lorsque la place manque.
- Ajout d'illustrations au README et d'un guide complet dans `docs/guide.md`.

## 1.1.0

- Séparation de la colonne de droite en cinq panneaux : Score, Agir, Compte, Contributions et Versions.
- Les panneaux, la liste et la console peuvent être déplacés par leur barre de titre, empilés en onglets, détachés sur un autre écran ou masqués.
- Ajout du menu Affichage > Panneaux, qui permet de réafficher un panneau ou de rétablir la disposition d'origine.
- La disposition, la taille et la position de la fenêtre sont conservées après la fermeture.

## 1.0.0

- Distribution d'installateurs pour Windows, Debian, Ubuntu et Mint. Python est inclus.
- Affichage des contributions récentes du compte dans la colonne de droite, y compris celles déjà annulées. Un clic permet de les ouvrir dans un onglet.
- Ajout d'un aperçu des messages tels qu'ils seront affichés sur Wikipédia, avec un avertissement si un modèle n'existe pas.
- Possibilité d'avertir un contributeur sans révoquer sa modification (L).
- Possibilité d'accueillir un nouveau compte (N), avec le message de Wikipédia ou un message personnalisé.
- Possibilité de suivre un compte ou une page (Maj+U, Maj+A, Ctrl+L). Les modifications concernées sont affichées en haut de la liste.
- Ajout d'un journal des actions effectuées depuis l'ouverture (Ctrl+J).
- Correction des boutons « Supprimer la page » et « Bloquer » de la colonne de droite, qui ne réagissaient pas au clic. Seules les touches S et B fonctionnaient.

## 0.14

- Ajout d'une fenêtre de configuration réunissant les messages et motifs personnalisés et ceux fournis par Vigie.

## 0.13

- Ajout d'un bouton « + » permettant d'ouvrir la modification suivante dans un onglet.

## 0.12

- Prise en charge de Linux.

## 0.11

- Ajout des onglets et de l'actualisation complète avec F5. Les pages supprimées sont désormais retirées de la liste.
