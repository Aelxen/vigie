<div align="center">

<img src="docs/images/banniere.png" width="100%" alt="Vigie. La patrouille de Wikipédia en français, rapide, claire et au clavier.">

<br>

[![Dernière version](https://img.shields.io/github/v/release/Aelxen/vigie?label=version&color=2f66d6)](https://github.com/Aelxen/vigie/releases/latest)
[![Windows, macOS, Linux et FreeBSD](https://img.shields.io/badge/Windows%20%C2%B7%20macOS%20%C2%B7%20Linux%20%C2%B7%20FreeBSD-15181d)](#installation)
[![Licence GPL v3](https://img.shields.io/badge/licence-GPL%20v3-1f9254)](LICENSE)

**[Télécharger](https://github.com/Aelxen/vigie/releases/latest)** &nbsp;·&nbsp; [Guide](docs/guide.md) &nbsp;·&nbsp; [Nouveautés](CHANGELOG.md) &nbsp;·&nbsp; [Signaler un problème](https://github.com/Aelxen/vigie/issues)

</div>

<br>

Vigie est un logiciel de lutte contre le vandalisme, conçu pour Wikipédia en français. Il suit les modifications récentes, place les plus douteuses en haut de la liste et réunit au même endroit ce qu'il faut pour décider : le diff, l'historique de la page et le passé du compte.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/fenetre-sombre.png">
  <img src="docs/images/fenetre-clair.png" alt="La fenêtre de Vigie : la liste triée par risque à gauche, le diff au centre, le score et les actions à droite">
</picture>

## Fonctions

**Trier.** Vous choisissez les comptes et les pages à surveiller. Chaque modification reçoit un score de 0 à 100, calculé à partir d'ORES et de Lift Wing, les modèles de Wikimedia. Les diffs suivants se chargent d'avance.

**Agir.** Révoquer, avertir, accueillir, protéger, bloquer : chaque action a sa touche et utilise les modèles de frwiki, ou vos propres messages. Une révocation faite par erreur s'annule avec Ctrl+Z.

**Comprendre.** Contributions du compte, avertissements déjà reçus, filtres anti-abus déclenchés, pages souvent annulées. Vigie prévient aussi quand un autre patrouilleur est déjà passé.

**S'adapter à vos droits.** Un administrateur bloque, supprime et protège. Les autres comptes déposent la demande correspondante sur la bonne page de frwiki, depuis la même fenêtre. Les administrateurs ont aussi un mode à part, « Traiter les demandes », qui réunit celles que frwiki leur adresse.

> [!IMPORTANT]
> Un score élevé signale une modification à regarder. Il ne prouve pas un vandalisme : lisez toujours le diff avant d'agir.

### Nettoyer après un blocage

Une fois un compte bloqué, Vigie liste ses modifications encore en place. Vous choisissez les pages, elle les traite une par une et laisse de côté celles qui ont changé entre-temps.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/nettoyage-sombre.png">
    <img src="docs/images/nettoyage-clair.png" width="760" alt="La fenêtre de nettoyage : les pages à cocher avec leur score, et le diff de la page choisie">
  </picture>
</p>

### Une fenêtre à votre mesure

Les panneaux se déplacent, s'empilent ou se détachent sur un second écran. Vigie retrouve votre disposition à l'ouverture suivante. Seuils d'alerte, raccourcis clavier et messages se règlent dans la configuration, qui s'exporte vers un autre ordinateur.

<p align="center"><img src="docs/images/panneaux.png" width="760" alt="Vigie en thème sombre, avec une autre disposition des panneaux"></p>

## Installation

Téléchargez le fichier de votre système sur la [page des versions](https://github.com/Aelxen/vigie/releases/latest). Python est inclus.

| Système | Installation |
| :-- | :-- |
| **Windows** | Ouvrir `Vigie-…-windows.exe` |
| **macOS 14** et suivants, Apple ou Intel | Ouvrir `Vigie-…-macos.dmg`, puis glisser Vigie dans Applications |
| **Debian 12, Ubuntu 22.04, Mint 21** et suivants | `sudo apt install ./vigie_…_amd64.deb` |
| **Fedora** | `sudo dnf install ./vigie-….x86_64.rpm` |
| **openSUSE** Tumbleweed et Leap 16 | `sudo zypper install --allow-unsigned-rpm ./vigie-….x86_64.rpm` |
| **Arch, Manjaro** et autres distributions depuis 2022 | `chmod +x Vigie-x86_64.AppImage`, puis ouvrir ce fichier |
| **Linux sur ARM 64 bits** : Raspberry Pi OS 13, Debian 13, Ubuntu 24.04 et suivants | `sudo apt install ./vigie_…_arm64.deb`. Fedora et les autres : fichiers `aarch64` |
| **FreeBSD** | Pas de fichier à télécharger : [quelques commandes](docs/guide.md#lancer-le-code-sous-freebsd) suffisent |

Vigie signale ensuite les nouvelles versions et les installe avec votre accord. Elle peut aussi se lancer depuis son code, [sous Windows](docs/guide.md#lancer-le-code-sous-windows), [sous Linux](docs/guide.md#lancer-le-code-sous-linux) ou [sous FreeBSD](docs/guide.md#lancer-le-code-sous-freebsd).

> [!NOTE]
> Vigie n'est signée ni auprès de Microsoft ni auprès d'Apple, et le système vous avertit à la première ouverture.
>
> - **Windows** : choisissez « Informations complémentaires », puis « Exécuter quand même ».
> - **macOS** : fermez l'avertissement, ouvrez Réglages Système > Confidentialité et sécurité, puis cliquez sur [« Ouvrir quand même »](https://support.apple.com/fr-fr/guide/mac-help/mh40616/mac) dans l'heure qui suit.

## Prise en main

1. **Connectez-vous** avec votre compte, double authentification comprise, ou avec un [mot de passe de robot](https://fr.wikipedia.org/wiki/Special:BotPasswords) limité aux [droits utiles](docs/guide.md#avec-un-mot-de-passe). Sans connexion, ou sans le statut d'autopatrouillé, Vigie permet seulement de consulter.
2. **Entraînez-vous en mode Essai**, actif au premier lancement : Vigie décrit chaque action sans rien publier.
3. **Passez en mode Réel** avec le sélecteur en haut à droite. Les actions partent alors immédiatement sur Wikipédia.

| Touche | Action | Touche | Action |
| :-: | :-- | :-: | :-- |
| `Espace` | Passer à la suivante | `N` | Accueillir un nouveau compte |
| `R` | Révoquer ou annuler | `B` | Bloquer ou signaler le compte |
| `E` | Révoquer et avertir | `S` | Supprimer une nouvelle page, ou le demander |
| `M` | Révoquer avec un motif, sans message | `Maj` `P` | Protéger la page, ou le demander |
| `L` | Laisser un message sans révoquer | `Maj` `B` | Renvoyer un nouvel article au brouillon |
| `K` | Marquer comme relue | `F1` | Afficher tous les raccourcis |

## Sécurité et vie privée

- **Mot de passe.** Il est envoyé directement à Wikipédia. S'il est mémorisé, il reste dans le Gestionnaire d'identification de Windows ou dans le trousseau de clés de Linux.
- **Connexion par le navigateur.** Cette option (OAuth), qui évite de confier son mot de passe à Vigie, attend la validation de Wikimedia. Son bouton est grisé d'ici là.
- **Rapports de plantage.** Ils ne contiennent aucune donnée personnelle, et vous les relisez avant de les envoyer.

> [!WARNING]
> Ne partagez jamais un fichier `.crash`, `.dmp` ou `core`. Il peut contenir votre mot de passe.

## Contribuer

Vigie est un projet jeune, et les retours de patrouilleurs sont les plus utiles. Pour un bug ou une idée, ouvrez un [ticket](https://github.com/Aelxen/vigie/issues) ; le menu Aide > « Signaler un problème… » en prépare un. L'organisation du code est décrite [dans le guide](docs/guide.md#code).

## Licence

Vigie est un logiciel libre, distribué sous [licence publique générale GNU, version 3](LICENSE). Ce projet n'est pas affilié à la fondation Wikimedia.

<sub>Les captures viennent du mode démonstration : les pages et les comptes sont inventés.</sub>
