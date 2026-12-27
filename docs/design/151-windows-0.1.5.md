# Windows 0.1.5 au niveau du Mac — #151

Demande de l’utilisateur du 27 décembre 2026 : il travaille désormais sur un PC Windows. Le moteur et l’interface restent communs aux deux systèmes ; cette tranche met à niveau le paquet défini dans [#132](132-windows-desktop.md) et [#134](134-windows-bundled-tools.md), sans réécriture.

## Changements

- **Nom et version** : « Beat m » 0.1.5, comme sur Mac. Windows considère ce nom comme une nouvelle application : désinstaller « Beat m Prototype » s’il est présent. L’identifiant et le dossier de préférences ne changent pas, le choix de bibliothèque est donc conservé.
- **Fonctions déjà communes, désormais dans le paquet** : BPM et tonalité depuis l’audio (#143), coupe du blanc (#145), thèmes (#147).
- **Pochettes** : le FFmpeg de la 0.1.3 ne contenait ni décodeur WebP ni encodeur JPEG, nécessaires à la [conversion des miniatures de yt-dlp](https://github.com/yt-dlp/yt-dlp#post-processing-options). Ils sont ajoutés, sans composant GPL ou nonfree. Node passe en 24.24.0, comme sur Mac.
- **Fenêtres de choix** : un propriétaire invisible au premier plan évite qu’elles s’ouvrent derrière Beat m. Elles se ferment avec l’application, comme sur Mac depuis #138.
- **Notices** : les licences de Python, des dépendances directes (dont mutagen, GPL), de l’interface et de Beat m accompagnent les deux paquets, avec `scripts/engine_notices.py`.
- **Import** : les outils lancés par le moteur ne partagent plus son canal privé. Sous Windows, [Python se bloque au démarrage](https://bugs.python.org/issue34780) si son entrée est un canal déjà en lecture ailleurs : l’essai sur le PC de l’utilisateur dépassait à chaque fois le délai de 90 secondes. Ce défaut n’apparaissait pas dans la recette, qui lançait yt-dlp hors du moteur.
- **Affichage** : polices chargées avant l’interface et barres de défilement fines, car Windows les affiche en permanence.

## Contrôles

La recette du moteur figé s’applique maintenant aussi à Windows : Diagnostic prêt, analyse audio, exécution de JavaScript, téléchargement local d’un WAV et d’une image WebP, conversions en MP3 et JPEG, coupe du blanc. Le contrôle de l’application installée (#132, #134) vérifie en plus les notices.

L’installateur n’est pas signé : Windows peut afficher un avertissement SmartScreen. L’écoute physique, les fenêtres de choix et l’utilisation dans le logiciel de musique restent à confirmer sur le PC de l’utilisateur.
