<div align="center">

<img src="vigie/vigie.png" width="96" alt="">

# Vigie

**Surveiller les modifications récentes de Wikipédia en français et réagir vite au vandalisme.**

[Télécharger](https://github.com/Aelxen/vigie/releases/latest) · [Guide complet](docs/guide.md) · [Nouveautés](CHANGELOG.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/fenetre-sombre.png">
  <img src="docs/images/fenetre-clair.png" alt="Fenêtre de Vigie : la liste triée par risque à gauche, le diff au centre, le score et les actions à droite">
</picture>

</div>

## Pourquoi Vigie

Huggle existe depuis 2008 et rend toujours service, mais son interface a vieilli et il est conçu pour tous les wikis. Vigie est pensée d'abord pour Wikipédia en français : ses modèles, ses pages de demande et ses usages. Son code et son interface sont originaux.

## Ce qu'elle fait

- **Trier par risque.** Chaque modification reçoit un score de 0 à 100, tiré des modèles ORES et Lift Wing de Wikimedia. Un score élevé signale une modification à regarder, il ne prouve pas un vandalisme.
- **Agir en une touche.** Révoquer, avertir, accueillir, signaler, avec les modèles de frwiki ou tes propres messages.
- **S'adapter à tes droits.** Révocation ou annulation, suppression ou demande de suppression, blocage ou signalement.
- **Voir le contexte.** Les contributions du compte, les filtres anti-abus qu'il a déclenchés, et les pages si souvent annulées qu'une protection se discute.
- **Suivre un compte ou une page.** Leurs modifications passent en haut de la liste.
- **Essayer sans risque.** Au départ, le mode Essai décrit chaque action sans rien publier. Le mode Réel, en haut à droite, publie tout de suite.

## Installer

Télécharge le fichier de ton système sur la [page des versions](https://github.com/Aelxen/vigie/releases/latest). Python est inclus.

| Système | Installation |
| --- | --- |
| **Windows** | Ouvre `Vigie-…-windows.exe` |
| **Debian 12, Ubuntu 22.04, Mint 21** ou plus récents | `sudo apt install ./vigie_…_amd64.deb` |
| **Fedora** | `sudo dnf install ./vigie-….x86_64.rpm` |

L'installateur Windows n'est pas signé. Si « Windows a protégé votre ordinateur » s'affiche, clique sur « Informations complémentaires », puis « Exécuter quand même ».

Vigie signale les nouvelles versions à l'ouverture, et les installe si tu acceptes. Tu peux aussi la [lancer depuis son code](docs/guide.md#lancer-le-code-sous-windows).

## Se connecter

<img src="docs/images/connexion.png" width="420" align="right" alt="Fenêtre de connexion, avec le nom, le mot de passe et le choix de consulter sans connexion">

Utilise ton compte normal, avec double authentification si besoin, ou un [mot de passe de robot](https://fr.wikipedia.org/wiki/Special:BotPasswords).

La connexion [avec ton navigateur](docs/guide.md#avec-le-navigateur) (OAuth), sans donner ton mot de passe à Vigie, est en cours de validation par Wikimedia. Son bouton reste grisé d'ici là.

Ton mot de passe part directement à fr.wikipedia.org. Si tu choisis de le garder, il reste dans le coffre du système : Gestionnaire d'identification de Windows ou trousseau de clés sous Linux.

Sans connexion, tu peux consulter les modifications, mais pas agir.

Les droits à cocher pour un mot de passe de robot sont [dans le guide](docs/guide.md#connexion).

<br clear="both">

## Les touches à connaître

| Touche | Effet |
| --- | --- |
| Espace | Passer à la suivante |
| K | Marquer comme relue |
| R | Révoquer ou annuler |
| E | Révoquer et avertir |
| M | Révoquer avec un motif |
| L | Avertir sans révoquer |
| N | Accueillir un nouveau compte |
| S | Supprimer une nouvelle page, ou demander sa suppression |
| Maj+P | Protéger la page, ou demander sa protection |
| Maj+B | Renvoyer un article au brouillon de son créateur |
| B | Bloquer le compte, ou le signaler |
| F1 | Aide |

Toutes les autres sont [dans le guide](docs/guide.md#autres-raccourcis).

## Range la fenêtre à ta façon

Glisse chaque panneau par sa barre de titre pour le déplacer, l'empiler avec un autre ou le détacher sur un deuxième écran. Vigie retrouve ta disposition à l'ouverture suivante.

![Vigie en thème sombre, avec les versions sous la liste et les contributions à côté de la console](docs/images/panneaux.png)

## Ajoute tes messages

Avertissements, motifs de suppression et de blocage, accueil, signalements : la configuration montre les messages fournis et te laisse ajouter les tiens.

<p align="center"><img src="docs/images/configuration.png" width="700" alt="Fenêtre de configuration des messages et des motifs"></p>

## Signaler un problème

Aide > « Signaler un problème… » prépare un rapport sans donnée personnelle, puis ouvre un [ticket](https://github.com/Aelxen/vigie/issues). Après un plantage, Vigie le propose au lancement suivant.

**Ne partage jamais de fichier `.crash`, `.dmp` ou `core`** : il contient la mémoire de Vigie, donc peut-être ton mot de passe. Vigie n'en crée plus depuis la 1.7.1.

## Participer

Vigie est jeune. Un bug, une idée ? [Ouvre un ticket](https://github.com/Aelxen/vigie/issues). L'organisation du code et les tests sont décrits [dans le guide](docs/guide.md#code).

Les captures viennent de la démonstration : les pages et les comptes sont inventés.

## Licence

[Licence publique générale GNU, version 3](LICENSE).
