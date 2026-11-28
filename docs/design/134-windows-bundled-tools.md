# Windows autonome — #134

L’installateur x64 0.1.3 contient `engine/tools/ffmpeg.exe`, `ffprobe.exe` et `node.exe`. Python et yt-dlp restent embarqués comme dans #132. Aucun npm, installeur tiers, droit administrateur ou modification du PATH utilisateur n’est demandé. Le bootstrap WebView2 existant peut nécessiter Internet ; l’import YouTube également.

Le job Ubuntu standard construit les outils audio avec MinGW et le script `scripts/windows_media_tools.py`. Les archives FFmpeg 9.1, LAME 3.100 et Node 24.22.3 sont vérifiées par SHA256 dans `desktop/windows-tools.lock.json`. FFmpeg active les conteneurs/décodeurs audio AAC, MP3, Opus, Vorbis, FLAC, PCM et l’encodeur libmp3lame ; pas de composants GPL/nonfree ni d’encodage vidéo. Les sources non modifiées FFmpeg/LAME, leurs licences, la recette et les notices Node sont incluses dans `engine/tools/licenses`. Les composants demeurent remplaçables ; Beat m reste MIT.

Pour construire Windows localement, récupérer l’artefact `windows-media-tools` du workflow et le décompresser dans `desktop/src-tauri/resources/windows-tools`, puis lancer la construction desktop existante. Une construction refuse un manifeste différent du verrou ou une empreinte de binaire incorrecte. Le moteur figé résout les outils avant le serveur et avant la réentrée yt-dlp. Son PATH privé est hérité sans duplication ; le système et le registre ne changent pas.

La recette du setup installé utilise seulement System32/Windows dans son PATH de départ. Elle exige Diagnostic prêt, une exécution JavaScript avec Node inclus, un téléchargement yt-dlp depuis un serveur HTTP local de test et sa conversion WAV→MP3 avec les outils inclus, puis ffprobe vérifie le codec. Les garanties #132 de fenêtre, lecture Range, persistance, redémarrage et arrêt sont conservées. Les médias sont synthétiques ; aucune bibliothèque personnelle ni import YouTube tiers n’est utilisé en CI. Écoute physique, sélecteurs natifs et DAW demeurent à confirmer sur le poste utilisateur.

À la demande de l’utilisateur du 28 novembre, les déclenchements automatiques Windows sont retirés et le workflow est désactivé côté GitHub. Aucun nouveau runner/VM Windows pour tester sans demande explicite. La recette Windows déjà terminée avec succès est conservée ; les contrôles locaux et Checks Ubuntu restent utilisés.

Références : [distribution FFmpeg](https://ffmpeg.org/download.html), [licences FFmpeg](https://ffmpeg.org/legal.html), [LAME](https://lame.sourceforge.io/about.php), [Node](https://nodejs.org/en/download).
