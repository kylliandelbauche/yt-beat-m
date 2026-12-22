# Beat m pour Mac Apple Silicon — #138

## Utilisation

Le DMG local contient `Beat m.app`. Glisser l’application dans Applications puis éjecter le disque. Au premier lancement, ouvrir le dossier contenant `library.json` ou choisir un dossier vide pour créer une bibliothèque. Le choix du prototype desktop est conservé. Quitter tout autre moteur utilisant la même bibliothèque avant de l’ouvrir.

Le Mac cible n’a besoin d’aucun paquet à installer séparément. Python 3.13, yt-dlp, EJS, Node, FFmpeg et ffprobe sont inclus. La bibliothèque, la recherche et la lecture locale restent disponibles hors ligne. Les imports YouTube et les informations distantes nécessitent Internet.

Le paquet cible macOS 14 ou ultérieur sur Apple Silicon. Il porte une [signature locale ad hoc](https://v2.tauri.app/distribute/sign/macos/#ad-hoc-signing). La notarisation Apple et la publication d’un DMG pour le grand public restent hors de cette livraison.

## Construction sur Mac

Le poste de **construction** utilise les outils de ligne de commande Apple, Rust avec la chaîne du projet, uv et Node 24 avec npm. Depuis la racine du dépôt, après avoir quitté une éventuelle application lancée depuis le dossier de compilation, exécuter les deux commandes suivantes.

```sh
python3 scripts/desktop.py build
uv run --locked --group desktop python scripts/check_macos_package.py
```

Les sorties sont dans `desktop/src-tauri/target/release/bundle/`, sous `macos/Beat m.app` et `dmg/Beat m_0.1.5_aarch64.dmg`. Les archives de construction sont mises en cache sous `.local/macos-tools/sources` et vérifiées à chaque construction.

Le [verrou Mac](../../desktop/macos-tools.lock.json) fixe les sources et empreintes de FFmpeg 9.1, LAME 3.100 et du binaire officiel Node 24.24.0 arm64. La [recette](../../scripts/macos_media_tools.py) produit deux exécutables autonomes pour le son et les pochettes. Les [options de licence de FFmpeg](https://ffmpeg.org/legal.html) excluent les composants GPL et nonfree de cette compilation. Les archives audio originales, notices et instructions de reconstruction se trouvent dans `Contents/Resources/engine/tools/licenses`. Le moteur et ses sous-processus utilisent leurs propres outils sans changer la configuration du Mac.

## Contrôles

Le contrôle local vérifie le DMG, le monte en lecture seule, copie l’application dans un chemin avec espaces et accents, puis éjecte le volume. Il vérifie la signature, les architectures, les dépendances natives et l’absence de fichiers de bibliothèque. Le moteur déplacé démarre avec un PATH minimal et des préférences isolées.

Les tests vérifient le Diagnostic, l’exécution de JavaScript, le téléchargement local d’un WAV et d’une image WebP par yt-dlp, les conversions en MP3 et JPEG, la lecture partielle, la persistance d’un favori et la libération du port. Ce parcours se fait sans accès à YouTube. L’essai réseau et la vérification de la fenêtre native sont distincts. L’écoute physique et l’utilisation dans le logiciel de musique restent à confirmer dans #8.

Sur la copie installée, ouvrir le sélecteur de dossier puis quitter Beat m sans valider le choix. L’application, son moteur et le sélecteur doivent disparaître ensemble. La fermeture du canal privé annule les sélections en cours avant que le serveur attende la fin des requêtes. Le même mécanisme couvre la sélection d’un MP3 et d’une pochette.
