# BPM et tonalité estimés depuis l'audio (#143)

## Comportement

Le beatmaker est la première source : texte YouTube, puis page de vente liée dans la description. L'analyse du MP3 local passe après.

**BPM** : correction manuelle, texte source, page de vente, estimation audio. L'estimation ne remplit qu'un champ vide, signalée par `≈`.

**Tonalité** : une ou deux propositions, la plus sûre en premier.

| Le beatmaker publie | Première | Seconde |
| --- | --- | --- |
| Deux tonalités différentes | La mieux classée par l'audio | L'autre |
| Une tonalité | La sienne | Celle de l'audio, si elle diffère |
| Aucune | La plus probable selon l'audio, avec `≈` | La deuxième plus probable |

A# minor et Bb minor comptent pour une seule tonalité. Sans analyse exploitable, le texte YouTube précède la page de vente. Une correction manuelle, même vide, n'a pas de seconde proposition. Les filtres portent sur la première.

**Ordre des opérations** : l'analyse d'une prod attend la fin de la lecture de sa page de vente, réussie ou non. Actualiser lit aussi les pages des prods déjà présentes. Une page déjà lue ne l'est plus tant que ses liens ne changent pas ; une page en échec est relue à l'Actualiser suivant.

**Titre de la page de vente** : il peut différer de celui de la vidéo. La page est acceptée si les mots distinctifs concordent, ou si elle contient le nom de la prod cité entre guillemets. Un nom d'un seul mot demande en plus le même beatmaker.

L'analyse démarre après la publication de l'import et ne le retarde pas. Elle est locale. Le MP3 n'est ni modifié ni renommé : le nom du fichier garde uniquement les valeurs connues à l'import.

## Méthode

FFmpeg décode en mono 22 050 Hz, 10 minutes au maximum. Le calcul utilise NumPy seul (`audio_analysis.py`).

**BPM**
1. Attaques : flux spectral positif dans quatre bandes, environ 100 mesures par seconde.
2. Régularité : autocorrélation du quart de temps à 16 temps.
3. Précision : transformée de Fourier des attaques aux fréquences du temps, de la croche et de la double croche. Combiner autocorrélation et Fourier est l'approche des tempogrammes de Grosche et Müller.
4. Choix entre 60 et 200 BPM avec une préférence log-normale centrée sur 120 BPM, large d'une octave : ce sont les réglages par défaut de `librosa.feature.tempo`.
5. Refus sous une clarté de 0,3.

**Tonalité**
1. Pics du spectre, interpolation parabolique, correction de l'accordage global.
2. Somme par note, de do2 à si6 (MIDI 36 à 95).
3. Corrélation avec les profils majeur et mineur d'Albrecht et Shanahan (2013), dans les 24 tonalités.
4. Refus si la corrélation est inférieure à 0,7 ou si aucun BPM n'est trouvé.

## Mesures

Corpus : une bibliothèque locale de 23 fichiers, comparée aux valeurs publiées par les beatmakers. Commande, en lecture seule :

```sh
uv run python scripts/evaluate_audio_analysis.py CHEMIN_DE_LA_BIBLIOTHEQUE
```

| Mesure | Résultat |
| --- | --- |
| BPM à 4 % près | 17 sur 18 |
| Même mesure avec `librosa.feature.tempo` par défaut | 10 sur 18 |
| Tonalité exacte | 10 sur 16 |
| Tonalité relative ou quinte voisine | 4 sur 16 |
| Autre tonalité | 2 sur 16 |

Ajouter de 25 ms à 2 s de silence au début ne change le BPM d'aucun des 23 fichiers : le silence décale les temps, pas leur écart. La tonalité change pour un seul fichier, à 500 ms, entre deux tonalités voisines.

Pages de vente : 18 des 20 prods liées ont une page lisible. Le BPM du texte et celui de la page concordent 14 fois sur 14, la tonalité 6 fois sur 11.

Le BPM manqué est 95 au lieu de 190, soit la moitié. L'autre écart est un fichier annoncé à 140 et mesuré à 138.

Clartés mesurées : voix parlée 0,01, son tenu encodé en MP3 0,25, prods de 0,42 à 0,82. Le seuil de 0,3 vient de ces valeurs.

## Limites

- Le corpus est petit et a servi à comparer les variantes : ces résultats ne prédisent pas la précision sur d'autres prods. Le profil retenu est celui qui obtient la meilleure moyenne sur toutes les variantes essayées, pas celui de la meilleure variante.
- Les valeurs publiées peuvent être fausses ; elles n'ont pas été vérifiées à l'oreille.
- Un BPM peut sortir au double ou à la moitié de celui du beatmaker : les deux lectures décrivent le même rythme.
- Tempo constant supposé. Modes majeur et mineur seulement.
- Une tonalité estimée doit être vérifiée à l'oreille.

## Choix écartés

| Option | Motif |
| --- | --- |
| librosa | Entraîne numba, llvmlite, SciPy et scikit-learn, plus de 200 Mo installés, pour des fonctions réécrites ici avec NumPy |
| Essentia | Licence AGPL, dont les obligations s’étendraient à l’application distribuée |
| Beat This! | Code et poids sous MIT, mais demande PyTorch. À réévaluer si le tempo variable devient utile |
| S-KEY | Poids réservés à la recherche non commerciale |

## Exploitation

- Demande enregistrée dans `field_provenance.audio_analysis` (`queued`, `done`, `failed`, `skipped`), sans migration. Un arrêt pendant l'analyse la laisse en attente et elle reprend au démarrage suivant.
- `key_choice.py` recalcule les deux tonalités après chaque source. La seconde est dans `field_provenance.second_key`, le classement audio dans `audio_analysis.ranking`.
- `VERSION` dans `audio_enrichment.py` : l'augmenter après un changement de méthode pour qu'Actualiser relance les analyses.
- Le FFmpeg embarqué reçoit l'encodeur `pcm_s16le`. Les anciens paquets ne l'ont pas : reconstruire l'application avec `python3 scripts/desktop.py build`.

## Sources

- D. P. W. Ellis, « Beat Tracking by Dynamic Programming », 2007.
- P. Grosche et M. Müller, « Extracting Predominant Local Pulse Information from Music Recordings », 2011.
- [librosa.feature.tempo](https://librosa.org/doc/0.10.2/generated/librosa.feature.tempo.html).
- J. Albrecht et D. Shanahan, « The Use of Large Corpora to Train a New Type of Key-Finding Algorithm », Music Perception 31(1), 2013. Valeurs relues dans [MIDI Toolbox 1.1](https://github.com/miditoolbox/1.1/blob/master/miditoolbox/refstat.m).
- [Beat This!](https://github.com/CPJKU/beat_this) et [S-KEY](https://github.com/deezer/skey), pour les licences.
