# Architecture proposée

Statut : socle moteur/interface (#1), catalogue portable (#2), import YouTube (#3), grille et fiche détaillée (#4), cartes et lecteur de MP3 locaux (#15) disponibles. L’édition locale et les filtres musicaux avancés sont disponibles (#6).

Priorité du 29 octobre 2026 : validation locale sur Mac pour la phase actuelle ; recette Windows et lanceur à double-clic reportés à la demande de l'utilisateur. Conserver les chemins relatifs, le modèle portable et les adaptateurs existants ; ces choix évitent une réécriture lors d'une reprise future de Windows. Beatmakers puis Mes sons suivent la validation essentielle Mac, sans dépendre d'une recette Windows.

## Composants

| Composant | Choix proposé | Raison |
| --- | --- | --- |
| Interface | React, TypeScript, Vite, CSS avec variables de design | Grille et lecteur interactifs, typage et styles maîtrisés sans imposer un serveur de rendu |
| Moteur local | Python 3.13, FastAPI, Pydantic, uv | API typée, accès aux fichiers et proximité avec l'écosystème yt-dlp |
| Catalogue | SQLite via sqlite3, migrations SQL versionnées | Un catalogue local transportable, sans service de base de données séparé |
| Import | yt-dlp avec dépendances `default`, FFmpeg/ffprobe | Extraction de métadonnées, récupération audio et conversion MP3 |
| Runtime JavaScript | Node.js 24 LTS | Utilisé pour le frontend et explicitement configuré pour les challenges YouTube de yt-dlp |
| Vérification | pytest, Ruff, TypeScript/Oxlint et Playwright | Tester les opérations sur fichiers, les erreurs d'import, l'audio et les parcours utilisateur |

Les versions sont verrouillées dans `uv.lock` et `frontend/package-lock.json`. Le template Vite retenu utilise Oxlint, conservé à la place d'ESLint pour éviter une seconde configuration de lint. Pas de dépendances à `latest` lors d'une exécution normale. Playwright vérifie les parcours métier sur Chromium, avec une bibliothèque temporaire et un téléchargement simulé, sur Mac et Windows en CI.

## ADR-001 — Navigateur et moteur local

Décision proposée : un processus local sert l'API et le frontend compilé sur la même origine, lié à `127.0.0.1`. En développement, Vite relaie `/api` au moteur local. Le navigateur affiche l'interface ; le moteur télécharge, stocke et localise les fichiers.

L'application s'installe sur chaque machine, le dossier de données voyage. Les lanceurs Mac et Windows ouvrent le navigateur et affichent les diagnostics de dépendances. Les premières versions peuvent demander une installation documentée de Python/uv, Node et FFmpeg. Un exécutable autonome tout inclus ne fait pas partie du MVP.

Ce choix évite un hébergement distant pour les fichiers personnels. Il demande néanmoins un moteur en fonctionnement pendant l'utilisation et une installation sur chaque poste. La future distribution pourra être réévaluée sans changer le format de la bibliothèque.

## Évolution desktop — #122 (25 novembre 2026)

Tauri 2 devient le candidat desktop validé par l’utilisateur, sans remplacer le mode navigateur ni réécrire Python dans ce lot. Rust possède un sous-processus Python figé avec PyInstaller, ses ressources React et ses migrations SQL. Ce moteur réserve lui-même une socket sur 127.0.0.1 avec port alloué par le système, configure les protections existantes avec ce port puis annonce sa disponibilité sur son stdout privé après le démarrage effectif. La fermeture du pipe stdin demande l’arrêt des workers et libère la bibliothèque, y compris si le parent meurt. Le parent borne l’attente au démarrage et à l’arrêt.

La fenêtre charge cette seule origine HTTP locale : Range, médias et protection Origin/session restent identiques au navigateur. Aucune commande Tauri ni permission native n’est accordée au frontend distant ; les liens HTTP(S) externes partent vers le navigateur système et aucune fenêtre web externe n’est créée. Le catalogue et ses annotations ne sont pas convertis. Les préférences desktop sont dans un espace machine distinct (`yt-beat-m-desktop`) ; aucune bibliothèque personnelle n’est rouverte depuis les préférences web. Les références de sons externes restent locales au poste.

Le binaire figé redispatche les appels internes `-m yt_dlp` vers le module embarqué : `sys.executable` n’est plus un interpréteur Python. Les outils FFmpeg/ffprobe/Node restent des prérequis d’import dans cette tranche ; leur distribution autonome, leurs licences et les signatures appartiennent à un prochain lot. Le DMG produit est un artefact de test local sur l’architecture du Mac de compilation. Les tests Chromium ne remplacent pas la recette WKWebView ; la compilation Windows et la distribution publique restent non validées. Détails dans [la recette desktop](design/122-desktop-mvp.md).

## Outils privés de Windows — #134

Le job standard Ubuntu compile FFmpeg/ffprobe avec MinGW et LAME, en LGPL sans modules GPL/nonfree, et récupère le binaire officiel Node. `desktop/windows-tools.lock.json` fige les versions, URL et SHA256. Le cache est indexé par ce verrou et la recette ; un artefact du même workflow est vérifié puis copié dans `engine/tools` avant NSIS. Sources FFmpeg/LAME, licences Node et recette sont incluses dans ce répertoire, sans bibliothèque ni préférences utilisateur.

Avant le moteur et avant toute réentrée yt-dlp, le point d’entrée figé Windows place ce répertoire en tête du PATH de son seul processus. Les sous-processus héritent de ce choix ; ni registre Windows ni PATH de l’utilisateur ne sont modifiés. Diagnostic propose une réparation de l’application pour un composant manquant dans cette distribution. Aucun changement de schéma, API native Tauri ou permission supplémentaire. Mac et développement conservent leurs outils système.

Depuis #151, ces outils convertissent aussi les pochettes WebP en JPEG, comme sur Mac. Le script de notices est commun aux deux paquets et les fenêtres de choix Windows se ferment avec le canal privé du moteur. Voir [la mise à niveau 0.1.5](design/151-windows-0.1.5.md).

## Application Mac autonome — #138

Pour macOS arm64, Tauri conserve l’identifiant du prototype et les préférences du moteur desktop. Le paquet 0.1.5 contient React, les migrations, le moteur Python figé et ses outils privés. Le verrou Mac fige Node et les deux sources audio. Les empreintes SHA-256 sont vérifiées avant extraction. FFmpeg et ffprobe sont compilés avec LAME, le SDK système et la conversion des pochettes en JPEG. Les archives audio, la recette et les notices sont livrées avec les outils.

Seul le moteur figé sur Mac remplace son propre PATH par le répertoire embarqué puis les dossiers système macOS. Cette initialisation s’applique aussi à la réentrée yt-dlp. Les variables de configuration de Node héritées sont retirées. Les modes navigateur et développement conservent leurs outils système. Aucun nouveau privilège Tauri ni changement de schéma.

La [vérification du DMG](design/138-macos-autonome.md) porte sur une copie déplacée après éjection. Elle complète la CI Ubuntu et fait partie du lancement Mac manuel.

## ADR-002 — Bibliothèque transportable

```text
MaBibliotheque/
  library.json                 # identifiant et version du format
  catalog.sqlite3              # catalogue, tags, favoris, tâches
  audio/<uuid>/<Beatmaker_Titre_BPM_Tonalité>.mp3
  artwork/<uuid>.jpg
  staging/<job-uuid>/           # fichiers temporaires non publiés
  backups/                     # sauvegardes avant migration
```

Tous les chemins persistés dans le catalogue sont relatifs, utilisent `/` et ne contiennent ni lettre de lecteur Windows ni point de montage Mac. Ils sont résolus sous la racine configurée. Les nouveaux imports (#43) utilisent un nom lisible dans un sous-dossier UUID, avec nettoyage et longueur bornée pour Mac/Windows. Le dossier empêche les collisions entre noms identiques ; le titre affiché reste indépendant du nom physique. Les anciens chemins `audio/<uuid>.mp3` restent valides sans migration ni renommage.

Exception pour les MP3 déposés manuellement (#15) : l'indexage explicite conserve le nom et l'emplacement de l'original dans `audio`, avec un chemin relatif et une identité UUID au catalogue. Il ne réécrit pas le fichier. La durée et le titre ID3 sont lus avec Mutagen ; le nom du fichier sert de titre de repli. Les pochettes JPEG/PNG intégrées sont extraites dans `artwork` sous un nom UUID. Les chemins sortants et liens symboliques sont refusés. Les tests utilisent un son synthétique, jamais les fichiers personnels.

La racine absolue sélectionnée est une préférence propre à chaque machine, en dehors du catalogue portable. L'identifiant de bibliothèque permet de vérifier que le dossier réouvert est le bon. Un dossier inaccessible ne doit jamais provoquer la création silencieuse d'un catalogue de remplacement.

Une seule instance du moteur utilise une bibliothèque à la fois : verrou de processus multiplateforme maintenu pendant la session, récupération sûre après arrêt anormal. SQLite en mode journal DELETE et `synchronous=FULL` pour commencer ; vérifier la prise de verrou sur le système de fichiers réel du disque. Pas de bibliothèque sur partage réseau pour le MVP.

Avant migration : sauvegarde SQLite cohérente via l'API de sauvegarde, puis migration transactionnelle. Refuser une version de format plus récente que celle comprise par le moteur. Le transfert consiste à arrêter le moteur, éjecter proprement le disque et ouvrir le même dossier sur l'autre machine. Aucune synchronisation simultanée entre ordinateurs n'est prévue.

La compatibilité du format ne garantit pas la fiabilité de n'importe quel disque : la recette doit couvrir le système de fichiers réellement utilisé par l'utilisateur. Ne pas reformater son disque. En cas de déconnexion, arrêter les écritures et présenter une erreur récupérable.

## Modèle minimal

- `beats` : UUID, identifiant YouTube unique, URL source canonique, titre, chaîne, beatmaker optionnel, durée, publication YouTube optionnelle, ajout UTC, BPM optionnel, tonalité optionnelle, favori, chemins audio/pochette relatifs, description source, provenance des champs extraits.
- `tags` et `beat_tags` : libellé normalisé et type `style` ou `mood`, relations multiples.
- `source_links` : URL candidate de page d'achat, libellé, provenance et correction éventuelle.
- `import_jobs` : UUID, identifiant source, état, étape, progression disponible, message d'erreur, dates et beat créé.
- `schema_migrations` : versions de schéma appliquées.

La publication YouTube est une date et non un instant UTC fabriqué. L'ajout et les événements techniques utilisent des instants UTC. Les tags libres restent éditables ; pas d'ontologie musicale imposée.

## ADR-004 — Identité du producteur (#22)

La migration 2 ajoute l'identifiant YouTube stable de chaîne et une table de règles de noms dans le catalogue portable. Les nouvelles vidéos conservent cet identifiant ; pour les imports anciens qui ne le possèdent pas, une règle peut être attachée au nom de chaîne normalisé, avec cette limite indiquée dans la fiche. Une règle par nom déjà mémorisée reste un repli pour un nouvel import si aucune règle par identifiant ne s'applique ; elle peut donc aussi correspondre à une chaîne homonyme, ce qui est signalé. Une règle par identifiant est prioritaire. Aucun accès web automatique n'est ajouté.

Un crédit explicite cohérent propose le beatmaker ; sinon la chaîne sert de proposition identifiée comme telle. Des crédits contradictoires restent à préciser. Une collaboration explicite est conservée comme crédit collectif, sans créer ni fusionner arbitrairement des personnes.

Une correction par prod est prioritaire, y compris un champ volontairement vidé. Une règle mémorisée s'applique aux prochains imports sans crédit différent, ou dont le crédit correspond au nom corrigé ; elle ne masque pas une nouvelle collaboration ou un autre producteur explicitement crédité. La règle peut être retirée et la correction d'une prod peut revenir à la proposition automatique. L'actualisation des anciennes prods est une action explicite, locale et transactionnelle, qui conserve les corrections, les autres annotations et les médias.

Depuis #31, les candidats de crédit sont analysés avant la résolution des références me/myself/moi. Un auteur connu par règle et ses invités restent distincts dans cette résolution, même si le catalogue conserve encore un seul champ texte. Une règle corrigeant une collaboration permet de retrouver un auteur unique seulement si tous ses invités explicites sont conservés et qu’un seul nom corrigé reste. Une règle collective ne devient pas une identité personnelle. Un crédit entièrement nommé peut corroborer un crédit réflexif compatible ; sinon les contradictions restent ambiguous_credit.

Les provenances channel_self_credit, channel_alias_self_credit et unresolved_self_credit distinguent proposition de chaîne, règle mémorisée et auteur manquant. Elles appartiennent aux états automatiques réactualisables. Le crédit brut réflexif porte self_credit uniquement pendant l’analyse et n’est pas publié comme nom confirmé. Les corrections manuelles restent prioritaires. Les formes Compositeur/Compositrice sont reconnues avec séparateur explicite ; réseaux/copyright ne sont pas utilisés comme preuve d’identité. Aucun schéma ni lien marchand n’est modifié. La fiche expose une explication de provenance dans les attributs title et aria-description du champ existant, sans modifier sa géométrie.

## ADR-005 — Corrections et recherche locale (#6)

La fiche permet de corriger BPM, tonalité, styles, ambiances et liens d’achat. Le crayon de la fiche ouvre une édition unifiée (#33), y compris le titre et la description ; le beatmaker conserve les règles de proposition de #22. `PATCH /api/beats/{id}/metadata` modifie uniquement les champs transmis ; `null` vide le BPM ou la tonalité, `[]` vide les tags ou les liens. Les modifications sont validées avant une transaction unique et protégées par la session locale. Aucun lien marchand n’est récupéré par ce parcours.

Le schéma 2 possède déjà les tables nécessaires : aucune migration ni modification des médias. `field_provenance` marque chaque champ corrigé `manual`, y compris une valeur vide, et garde la première valeur remplacée et sa provenance sous `original_metadata`. Les dates restent inchangées ; une description corrigée conserve son texte d’origine dans la provenance. Les propositions de beatmaker continuent à consulter ce texte source. Les futurs enrichissements doivent ignorer ces champs marqués manuels ; les doublons d’import et l’actualisation des beatmakers les préservent déjà. Les liens corrigés portent également `manually_edited=1` et `provenance=manual`.

Les tags libres sont dédupliqués par catégorie sans casse, accents ni espaces superflus ; le premier libellé lisible est conservé. Les tonalités avec note et mode sont normalisées (Cmin, C minor et Do mineur correspondent). Les orthographes enharmoniques restent distinctes et aucune tonalité sans mode n’est inventée. Cette normalisation ne change pas l’extraction des descriptions, traitée séparément dans #27.

Depuis #27, `musical_keys` partage cette normalisation entre extraction, corrections et filtres. Les libellés français/anglais explicites et les notations compactes contiguës à un bloc BPM sont reconnus ; les candidats normalisés contradictoires produisent null. Les URL et adresses sont exclues et les notes compactes sans libellé sont restreintes au contexte musical. L’API présente également les anciennes valeurs françaises reconnues en anglais sans réécrire leurs enregistrements.

`POST /api/library/refresh` complète le scan et les beatmakers par `refresh_missing_keys`, dans une transaction de catalogue dédiée. Seules les tonalités absentes non marquées manual sont renseignées ; la provenance devient explicit_text et les autres champs de provenance sont conservés. Le titre/description originaux de original_metadata sont prioritaires lorsqu’une correction les a remplacés. La réponse musical_keys donne updated/preserved/unresolved ; la confirmation existante affiche le nombre de tonalités complétées hors du flux. Aucun accès réseau, changement de chemin, migration ou renommage n’est nécessaire. Les phases de refresh déjà réussies persistent si une phase ultérieure échoue ; l’opération peut être relancée.

`GET /api/catalog/filters` expose les valeurs utilisées dans toute la bibliothèque. La liste accepte des paramètres répétés `keys`, `makers`, `channels`, `styles`, `moods` : OU dans une catégorie, ET entre catégories, favoris et termes textuels. `bpm_min` / `bpm_max` sont inclusifs (0 exclu à 1000 inclus, bornes identiques pour une valeur exacte). Les options `*_missing` sélectionnent explicitement les données absentes et peuvent être combinées aux valeurs connues dans la même catégorie. Une plage inversée renvoie une erreur lisible. Les tris `added_desc`, `added_asc`, `published_desc`, `published_asc` utilisent l’identifiant comme départage stable et placent toujours les publications inconnues en dernier.

L’interface recharge la première page après changement de filtre et ignore les anciennes réponses de pagination. Le lecteur conserve son identité, son état lecture/pause et sa position pendant recherche et édition ; il ne dépend pas des cartes actuellement visibles.

## Intégration Officiel (#33)

Le composant Modal partage les garanties de fermeture, verrouillage de page et retour du focus entre fiche, Bibliothèque et Diagnostic. La fiche intercepte la fermeture en cas de brouillon modifié. L’édition utilise un seul PATCH transactionnel : annotations, titre/description et correction ou règle de beatmaker sont validés ensemble. Les contrôles de suppression de règle et de retour à la proposition sont préparés dans le brouillon puis appliqués par Save. Les anciens endpoints beatmaker restent disponibles, avec la même logique réutilisée dans la transaction unifiée. La chaîne, les dates et la durée ne sont pas éditables via ce PATCH.

`POST /api/library/refresh`, protégé par session locale, enchaîne l’indexage MP3 puis le recalcul des beatmakers et retourne leurs résultats et le résumé de bibliothèque. Les opérations déjà réussies restent persistées si le stockage devient indisponible entre les étapes ; une relance est sûre, l’indexage étant dédupliqué et les corrections préservées.

La liste expose BPM et tonalité pour les cartes horizontales. La disposition est une préférence de ce navigateur (`beat-m-layout`), sans chemin ni donnée musicale dans le stockage navigateur ; aucune migration du catalogue. L’import montre les tâches actives, erreurs récupérables et la dernière tâche explicitement importée, sans dépliant d’historique. Le taux du téléchargement n’est pas transformé en estimation globale : une conversion reste indéterminée, 100 % est réservé à l’état completed.

La confirmation de sauvegarde remplace temporairement l’icône du bouton existant par une coche ; une zone d’annonce accessible hors du flux donne le résultat. Les erreurs et la demande d’abandon occupent une surface superposée dans la fiche, avec actions accessibles. Aucun de ces états ne crée de ligne supplémentaire entre l’en-tête et les colonnes (#37).

Depuis #66, une demande d’ouverture automatique porte une confirmation onShown. La galerie confirme lorsque la fiche est ouverte, immédiatement ou après la file protégeant un autre brouillon. Le panneau d’import masque alors la progression de cette tâche jusqu’à une nouvelle tentative explicite. Le slot de 20 px reste en place ; les tâches backend et leur historique ne sont ni supprimés ni modifiés. Les anciennes réussites et le repos n’affichent aucun rail. Un doublon déjà prêt ouvre également sa fiche sans laisser une progression persistante.

## ADR-003 — Import sérialisé et récupérable

1. Valider le lien et extraire un identifiant vidéo YouTube ; accepter uniquement les hôtes et formes d'URL prévus. Les playlists seules sont hors MVP.
2. Créer une tâche persistante, dédupliquée sur l'identifiant source. Un seul worker traite les tâches ; l'interface continue de répondre.
3. Lancer yt-dlp dans un sous-processus, avec arguments séparés, sans shell et sans configuration utilisateur implicite. Utiliser l'environnement Python verrouillé et un runtime Node explicitement configuré. Ne pas charger automatiquement des plugins locaux.
4. Extraire les métadonnées et télécharger dans le dossier temporaire de cette tâche. Désactiver le téléchargement de playlist. Limiter les reprises, la durée et les ressources ; fournir des erreurs lisibles pour vidéo indisponible, réseau, dépendance manquante ou stockage plein.
5. Convertir vers MP3 et normaliser la pochette. L'encodage ne recrée pas une qualité absente de la source.
6. Vérifier l'audio avec ffprobe ; publier les fichiers sur le même volume puis enregistrer la prod dans une transaction. Seules les prods prêtes sont visibles dans le catalogue.
7. Nettoyer les temporaires, arrêter les sous-processus au shutdown et marquer les tâches interrompues. Au redémarrage, réconcilier les fichiers déplacés mais non enregistrés et proposer une relance explicite ; aucun fichier partiel ne devient une prod prête.

Un second import du même identifiant retrouve la prod ou la tâche existante, y compris pour une autre forme d'URL. Les corrections manuelles ne sont pas écrasées.

Le téléchargement dépend des évolutions de YouTube. Prévoir un diagnostic de version et une procédure de mise à jour contrôlée de yt-dlp/EJS avec essai réel, sans mise à jour automatique invisible au lancement.

## API et lecture

Depuis #130, la sélection visuelle de prod est un état local distinct de la piste audio et de la fiche protégée. Play sélectionne son UUID ; Pause ne le réinitialise pas. La fiche disponible suit cet UUID sans changer l’ouverture du volet, le focus ou les filtres. Elle signale les éditions, sauvegardes et interactions imbriquées pour empêcher un démontage implicite. Les imports différés restent prioritaires à la fermeture d’un profil lorsque la fiche est disponible. Aucun changement d’API, de schéma ou de média.

Ressources disponibles : bibliothèque/diagnostic, tâches d'import, liste et fiche des prods, favori persistant et fichiers audio/pochette. La liste est paginée après filtrage et combine recherche textuelle normalisée (titre, beatmaker, chaîne, tags), favoris et catégories musicales. La localisation du MP3 est disponible depuis la fiche (#7, #41).

Le fichier audio est servi avec les requêtes HTTP Range pour permettre le déplacement dans la piste. Tester les statuts 200, 206 et 416, ainsi que l'absence du fichier. Un seul élément audio persistant dans l'interface évite la lecture simultanée de plusieurs cartes. Les fichiers et pochettes sont servis localement, sans dépendance à un embed YouTube.

La validation du lecteur (#5) couvre également ses contrôles natifs au clavier (pause/reprise, déplacement et volume). Le volume et le mode muet sont conservés en mémoire de la galerie lors du remplacement de la piste ; ils ne créent pas de préférence dans le catalogue. Après une erreur de média, une nouvelle activation de Play recharge explicitement la source locale afin de permettre une reprise après rétablissement du fichier. Le rejet de play() conserve alors le message de fichier indisponible au lieu de le remplacer par un conseil de lecture inadapté. L'erreur porte l'identifiant de la piste : elle apparaît dans le retour hors flux de la galerie et, lorsque sa fiche est ouverte, dans la surface superposée de celle-ci. Les erreurs d'édition restent prioritaires ; masquer l'erreur audio rend le focus au bouton Play sans altérer le brouillon. Une reprise efface l'erreur audio. Les événements d'anciens éléments restent ignorés. Aucun changement de disposition ou de format de bibliothèque.

L'action de localisation reçoit un identifiant de prod, jamais une commande ni un chemin libre. Le moteur résout le chemin validé et appelle Finder (`open -R`) ou l'Explorateur Windows pour sélectionner le fichier, en adaptant l'encodage et le passage des arguments à chaque système. Vérifier sur les OS réels, avec espaces et accents.

## Protection du moteur local

- Écoute sur boucle locale uniquement ; pas d'ouverture sur le réseau local.
- Valider Host et Origin, pas de CORS générique ; protection des actions de modification et de localisation par secret de session local et vérification d'origine.
- Résoudre et vérifier tous les chemins sous la bibliothèque, y compris les liens symboliques ; pas de lecture arbitraire de fichiers.
- Aucune exécution de commande provenant du titre, de la description ou d'un champ utilisateur.
- L'import n'accepte pas une URL arbitraire vers une ressource locale ou un autre service ; les liens marchands sont affichés, pas récupérés par le backend dans le MVP.
- Les descriptions sont du texte non fiable ; pas de HTML brut injecté. Liens externes HTTP(S) uniquement.
- Aucun fichier personnel, cookie navigateur, jeton ou chemin utilisateur complet dans les fixtures, logs publiés ou dépôt.

## Références vérifiées

Documentation primaire consultée le 24 octobre 2026 ; les compatibilités doivent être revérifiées lors du verrouillage des versions.

- [Vite : installation et prérequis Node](https://vite.dev/guide/)
- [FastAPI : réponses fichier](https://fastapi.tiangolo.com/advanced/custom-response/)
- [Starlette : FileResponse et HTTP Range](https://www.starlette.dev/responses/)
- [SQLite : usages locaux et format transportable](https://www.sqlite.org/whentouse.html)
- [SQLite : journaux WAL](https://www.sqlite.org/wal.html)
- [SQLite : garanties et limites des commits](https://www.sqlite.org/atomiccommit.html)
- [yt-dlp : dépendances, métadonnées et post-traitement](https://github.com/yt-dlp/yt-dlp)
- [yt-dlp : runtime JavaScript et composants EJS](https://github.com/yt-dlp/yt-dlp/wiki/ejs)

## Sélecteur natif de dossier (#35)

`POST /api/library/pick-folder` est protégé par origine et jeton de session et n’accepte ni commande ni script fourni par le navigateur. Le moteur lance un script fixe avec arguments séparés (`osascript` et dialogue macOS ; PowerShell en STA et FolderBrowserDialog sur Windows), sans `shell=True` ni interpolation d’entrée utilisateur. Le choix retourne un chemin ou null à l’annulation, sans ouvrir ni créer une bibliothèque. Le gestionnaire existant valide ensuite l’ouverture/création explicite.

Une seule fenêtre native peut être ouverte par moteur ; le sélecteur ne détient pas le verrou de bibliothèque, afin de laisser les lectures et imports répondre. Le délai de cinq minutes et les erreurs natives rendent un message récupérable et libèrent le verrou du sélecteur. Les OS non pris en charge ou moteurs sans session graphique conservent la saisie manuelle. Le chemin choisi reste local à l’interface et aux préférences machine ; aucun changement du catalogue portable.

## Import et fiche épurés (#39)

Le frontend suit les tâches actives toutes les 250 ms et actualise le catalogue avant de demander l’ouverture unique d’une nouvelle réussite. Les tâches déjà terminées au premier relevé servent de référence historique et ne rouvrent pas leur fiche. Les tâches actives au chargement restent suivies. Une fiche déjà ouverte retarde les ouvertures automatiques suivantes dans une file locale, évitant la destruction d’un brouillon. Les doublons prêts ouvrent la fiche existante directement.

La barre est rendue en CSS et ARIA, sans composant progress natif : couleur menthe et largeur contrôlée par les mesures ; animation distincte pour les étapes non mesurables, respect de la réduction des animations. Le signal yt-dlp est sollicité au plus toutes les 0,2 s. Un test du vrai processus yt-dlp sur un serveur HTTP local contrôlé valide plusieurs pourcentages intermédiaires, sans contacter YouTube ni importer de média personnel.

La fiche ne prépare plus de corrections de tags/règles/provenance. Elle envoie uniquement les champs visibles modifiés et remplace le premier lien si son URL change ; les liens secondaires et annotations sont préservés par le PATCH partiel existant. Aucune migration. Les anciennes fonctions avancées restent disponibles dans le moteur, sans contrôles dans cette fiche.


## Lecture et localisation depuis les pochettes (#41, #7)

Les boutons Play/Pause des deux dispositions et de la fiche utilisent le même élément audio persistant. Les événements natifs play, pause, ended et error déterminent l’icône, y compris avec les contrôles du lecteur. Une pause/reprise sur la même prod ne recrée pas l’audio ; un changement de prod remplace sa source. Les événements et rejets tardifs d’un ancien élément sont ignorés. Les recherches, changements de disposition et fiches ne touchent pas à la position de lecture. Les boutons gardent leurs dimensions.

La zone de progression conserve 24 px, au repos comme pendant l’import ; la marge avant la bibliothèque passe à 16 px sur ordinateur et petite fenêtre.

`POST /api/beats/{UUID}/reveal` exige l’origine locale et le jeton de session. Le moteur résout le chemin relatif enregistré avec `media_path`/`safe_path`, vérifie le fichier et bloque les sorties de bibliothèque et liens symboliques. Aucun chemin fourni par le navigateur n’est utilisé. Le verrou de sélection de bibliothèque reste détenu pendant la résolution et l’appel natif. Fichier absent, disque déconnecté et erreur système donnent un message récupérable sans déplacer la fiche. Aucune migration.

macOS utilise `/usr/bin/open -R` avec arguments séparés et délai de dix secondes. Windows appelle les API Unicode `SHParseDisplayName` puis `SHOpenFolderAndSelectItems` avec un item et cidl=0 : l’Explorateur ouvre le dossier parent et sélectionne le MP3. COM est initialisé dans le thread de requête puis libéré, ainsi que la mémoire de l’item, même en erreur. Cette voie évite les ambiguïtés de guillemets et virgules d’une ligne de commande Explorer ; aucune exécution shell. Référence : [Microsoft — SHOpenFolderAndSelectItems](https://learn.microsoft.com/en-us/windows/win32/api/shlobj_core/nf-shlobj_core-shopenfolderandselectitems). La recette Windows avec interface graphique et disque physique reste dans #8.


## Nommage lisible à la publication (#43, #47)

Le worker calcule le beatmaker et le nom final dans la même transaction que la publication, après vérification du MP3 ; une règle mémorisée concurrente ne peut pas désynchroniser le nom et le catalogue. `audio_filename` produit quatre champs séparés par `_`, puis `.mp3` : `Beatmaker_Titre_150BPM_Tonalité.mp3`. Les espaces Unicode, tabulations et retours à la ligne deviennent `-` dans chaque champ avant nettoyage des contrôles ; aucun espace ne subsiste, y compris dans les replis. Le nombre et BPM sont collés. La normalisation NFC conserve les accents ; les caractères interdits Windows et contrôles sont nettoyés, les noms réservés neutralisés et chaque champ borné. La taille totale reste sous 180 octets même en Unicode décomposé, sans tronquer la fin musicale au profit d’un long titre. Le chemin complet dépend toujours de la racine choisie et des limites du système de fichiers.

La publication conserve un chemin relatif dans le schéma 2 existant. Le dossier UUID est créé exclusivement, après contrôle de tous les fichiers cibles et avant le marqueur de publication ; un emplacement préexistant n’est jamais revendiqué. Le marqueur est écrit avant les déplacements pour permettre la reprise en cas d’arrêt. Le nettoyage accepte les anciens fichiers UUID et le nouveau nom uniquement sous le dossier de cette tâche ; empreinte SHA-256 et absence de référence au catalogue restent obligatoires. Un fichier remplacé, étranger ou référencé est conservé. Seuls les dossiers devenus vides sont retirés. Le scan de MP3 manuels reste limité au premier niveau de `audio` ; les fichiers importés dans les sous-dossiers sont déjà catalogués par le worker.

Pas de renommage des fichiers existants ou après édition des métadonnées. Lecture Range et localisation résolvent le chemin relatif enregistré, sans dépendre de son nom ni de la racine du disque. Référence des contraintes : [Microsoft — Naming Files, Paths, and Namespaces](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file).


## Polices locales et rôles typographiques (#51)

`Typography.css` déclare deux familles locales : Open Sans variable 400–700 pour le texte et Poppins 600 pour les titres. Les WOFF2 et leurs licences se trouvent dans `frontend/public/fonts`, puis dans le build servi sur la même origine. Deux liens preload permettent de démarrer leur chargement avant le rendu React ; font-display optional et des replis système préservent la lisibilité et évitent une substitution tardive si le chargement est lent. Aucun endpoint ni domaine externe n’est ajouté au moteur ou à sa CSP. Les données, médias, migrations et préférences restent inchangés.

## Champs persistants de la fiche (#55)

La consultation et l’édition partagent des inputs/textarea natifs persistants avec readonly ; le texte complet reste dans les valeurs contrôlées React et ne devient jamais du HTML injecté. Le champ titre utilise un défilement local de consultation interruptible au survol/focus, arrêté pendant l’édition et désactivé en mouvement réduit. Les positions de consultation sont conservées ; aucun autofocus ne recadre les champs. Les valeurs françaises de tonalité utilisent la normalisation existante du moteur et une valeur inchangée n’est pas patchée. Aucune modification d’API, migration ou persistance supplémentaire. Les tests navigateur inspectent les boîtes du contenu et les rectangles du texte réellement rendu, y compris les éditeurs natifs Chromium, dans les états de lecture, sauvegarde et erreur.

## Cycle des dialogues (#56)

`useModalLifecycle` conserve le dialogue natif et son contenu jusqu’à la fin de la sortie. Web Animations anime uniquement opacité/transform ; une fermeture pendant l’entrée repart des styles calculés courants. Le garde `canClose` est évalué avant toute animation. Le contrôleur de fermeture permet un abandon approuvé ou une opération de bibliothèque déjà réussie ; les changements de bibliothèque sont différés jusqu’au commit de fermeture. Les autres contrôles deviennent inertes pendant la sortie, le focus reste dans la fenêtre, puis revient au déclencheur ou à un repli après le commit React. Animations et callbacks périmés sont nettoyés au démontage. Aucun changement d’API, de catalogue, de migration ou de média.

## Entités Beatmaker (#62)

La migration 3 ajoute beatmaker_profiles (UUID, nom, réseaux et sites de vente, photo BLOB et type MIME, dates), beat_profile_links (prod, profil, ordre) et beats.profile_assignment (auto/manual). Les JPEG/PNG sont limités à 2 Mo et restent dans le catalogue portable. Sauvegarde avant migration ; tables et reprise des crédits sont créées dans la même transaction. Un échec de reprise restaure la version précédente et conserve la sauvegarde.

beats.beatmaker conserve le crédit et sa provenance pour compatibilité ; il n'est pas le modèle de relation. L'API des prods ajoute beatmakers, liste d'identifiants et noms. Recherche et filtres consultent les associations. profile_ids sélectionne les identités précisément, même homonymes ; makers reste compatible avec les noms et consulte les profils avant le repli sur un crédit non associé. unassigned_profiles retrouve les prods sans profil.

La reprise automatique utilise crédits explicites et alias confirmés. Les collaborations sont séparées selon les motifs explicites du parseur ; un nom manuel contenant un séparateur reste non associé s'il n'est pas corroboré. Les références réflexives non confirmées ne créent pas de profil pour l'auteur supposé ; les invités explicites restent distincts. Les clés automatiques combinent source et nom normalisé. Une association manuelle unique dans la même chaîne peut corroborer une identité ; les homonymes concurrents restent ambigus. Les associations manuelles, y compris une sélection vide, sont prioritaires lors des actualisations et réimports.

GET/POST /api/beatmakers et GET/PATCH /api/beatmakers/{UUID} exposent les profils. La liste est paginée ; la fiche retourne un aperçu borné à 20 prods, avec compteur total exact et accès à la galerie filtrée. Les photos sont servies par UUID, MIME fixe, nosniff et sans cache persistant ; aucune URL d'image externe n'est récupérée. Mutations et photos exigent la session locale et l'origine autorisée.

PATCH /api/beats/{UUID}/metadata accepte beatmaker_ids dans la transaction existante : UUID validés, dédupliqués, au maximum 20. Une référence absente annule toute la modification. Une correction textuelle et une sélection de profils ne peuvent pas être envoyées ensemble. Le renommage d'un profil ne change pas les identifiants, crédits d'origine ou noms physiques des médias. Les anciens endpoints de correction restent disponibles.

La galerie reste montée pendant la navigation ; son lecteur reste hors du contenu masqué. Les profils et sélections réutilisent les dialogues natifs, le verrouillage du fond, les transitions et le retour du focus. Champs persistants, messages hors flux et emplacements fixes préservent la géométrie. Les actualisations du catalogue n'écrasent pas un brouillon de profil ; les imports terminés attendent sa fermeture.


## Coût des validations hébergées — 29 octobre 2026

Après l’alerte de quota Actions, les tests restent exécutés localement sur Mac. Le workflow hébergé devient manuel (workflow_dispatch), Linux par défaut et Mac seulement en option. Aucun push, PR ou fusion ne déclenche de job. Une concurrence par branche annule les exécutions devenues obsolètes ; chaque job est borné à 15 minutes. Le déclenchement manuel reste optionnel et consomme le quota du compte : ne pas le lancer sans demande explicite. Les réglages de facturation du compte ne sont pas modifiés.

## Identités, fusion, suppression et portraits (#71)

La migration 4 ajoute profile_sources (clé de chaîne/crédit → UUID canonique ou NULL pour un retrait mémorisé), profile_redirects (ancien UUID → profil canonique ou NULL), aliases, attribution, photo_origin et photo_checked_at. Sauvegarde SQLite et reprise transactionnelle restent celles du moteur. La reprise rapproche les anciennes références de chaîne seulement lorsque l’identifiant stable est unique ; les variantes de marque « prod » sont comparées uniquement à leur propre chaîne. Aucun regroupement global par nom approchant. Les crédits sources des prods et leurs fichiers restent intacts.

Les fusions déplacent les relations sans doublons, préservent l’ordre et réunissent réseaux/sites (au plus dix de chaque ; dépassement refusé sans mutation). La destination conserve son nom et sa photo ; une photo source peut compléter une destination vide sauf retrait manuel. Les anciens noms deviennent des alias recherchables. Les anciennes références et filtres par UUID se résolvent vers le profil canonique. Suppression : associations retirées et références mises à NULL, sans suppression de prods/médias. Une réassociation manuelle explicite peut réactiver un crédit retiré.

POST /api/beatmakers/{UUID}/merge-preview et /merge reçoivent target_id ; DELETE /api/beatmakers/{UUID} supprime le profil. POST /api/beatmakers/{UUID}/photo-refresh remet en file une demande de portrait. Ces mutations utilisent la protection de session et d’origine existante. Les API lecture/édition/photo acceptent les UUID fusionnés et renvoient le profil canonique ; un UUID supprimé ne sélectionne jamais l’ensemble du catalogue.

Un second worker annulable, séparé de l’import, extrait les métadonnées publiques de chaîne avec yt-dlp (playlist-items 0, aucune vidéo/audio téléchargée). Le rattachement au crédit source unique permet de suivre la chaîne enregistrée même si son nom affiché diffère du nom du profil ; aucune photo d’uploader n’est attribuée à un invité. Les URLs de chaîne suivent l’identifiant UC enregistré. S’il manque sur un ancien import, une extraction de la vidéo d’origine retrouve cet identifiant avant de lire la chaîne. Un handle est utilisé uniquement lorsqu’il est explicitement crédité avec @, jamais déduit du nom affiché ; les images HTTPS sont limitées à yt3.googleusercontent.com et yt3.ggpht.com, redirections contrôlées, délais et taille de 2 Mo, JPEG/PNG validés. Pas de proxy hérité pour le téléchargement d’image. Photos dans le BLOB portable existant ; pas de réseau à chaque rendu. Un échec est temporisé 24 h, une relance manuelle reste possible. Suppression/fusion ou photo manuelle concurrente prime sur un téléchargement tardif.

Les actions de gestion utilisent des fenêtres centrées et des emplacements fixes ; le choix de destination, l’aperçu, l’attente et l’erreur gardent la géométrie. La fiche Paper conserve ses dimensions ; les actions de gestion occupent l’espace sous l’identité. Annuler rend le focus au déclencheur ; les brouillons et le lecteur restent montés. Validations hébergées toujours manuelles ; tests locaux et réponses réseau contrôlées pour la recette automatisée.

Référence de l’extraction : [yt-dlp — options et métadonnées](https://github.com/yt-dlp/yt-dlp#usage-and-options).

## Liens de chaîne des profils (#76)

GET /api/beatmakers/{UUID} ajoute youtube_channels, liste dédupliquée de liens canoniques construits depuis les identifiants UC des sources associées. La sélection de source est partagée avec les portraits ; un invité ne reçoit pas le lien de l’uploader. Un handle @ explicitement crédité constitue un repli. Le rendu ne déclenche aucun réseau YouTube, aucune migration ni changement de média. Les références anciennes sans identifiant doivent être complétées depuis leur vidéo d’origine ; les liens ne sont pas inventés depuis les libellés.

## Interface Paper Officiel (#78)

`ShellProvider` partage les états des volets, réglages, rubrique de fiche et favoris. `ThemeProvider` porte le thème, enregistré par le moteur (#147). Le moteur et le modèle portable restent inchangés. Le catalogue ajoute seulement les tableaux styles/moods à la projection de liste, obtenus par requête groupée pour la page courante ; aucune migration ni réécriture de médias.

La grille principale réserve les colonnes des volets. La fiche est une région non modale, avec nœuds de champs persistants, messages hors flux et garde de brouillon lors d’un changement de prod ou d’un repli. Les sélections d’identités/tags sont locales jusqu’à Save. Les profils et réglages restent des dialogues natifs avec verrouillage et restitution du focus. Changer de bibliothèque rend le focus à la recherche après le commit.

Le lecteur et l’élément audio persistent hors des contenus masqués. Les contrôles sont explicites ; le volume et la tonalité utilisent des popovers natifs dans la couche supérieure, positionnés par rapport au déclencheur. Le panneau d’import reste monté dans son emplacement de navigation même quand celle-ci se replie. La réserve de hauteur du catalogue protège les états asynchrones et se recalcule pour un changement volontaire de disposition ou de largeur.

Les styles actifs sont les tokens de thèmes, la feuille #78 et les styles de profils conservés. Les anciennes feuilles de présentation non importées sont retirées. Les fontes sont locales. Voir [références et vérification #78](design/78-paper.md).

## Vocabulaire commun et filtres (#80)

Le schéma 5 ajoute catalog_tags (libellé unique en comparaison binaire, clé de recherche normalisée) et beat_catalog_tags (prod, entité, position). Les catégories historiques restent dans tags/beat_tags ; aucun déplacement de média. La migration est sauvegardée et transactionnelle, réunit les libellés exactement égaux et préserve les variantes. Les nouvelles associations sont ordonnées pour ne pas permuter au retour de Save.

MetadataUpdate.tags est une liste commune (au plus 120). Les libellés existants sont conservés tels quels ; les nouvelles saisies suivent la validation de texte lisible et les espaces superflus sont nettoyés. Le PATCH archive la valeur précédente et les origines historiques ; retirer une valeur retire aussi ses associations historiques correspondantes. Les anciens PATCH styles/moods restent compatibles, en conservant les valeurs communes non catégorisées. Mélanger les deux conventions dans un PATCH est refusé atomiquement.

Les projections liste/détail/options ajoutent tags ; la liste utilise une requête groupée. Le filtre répété tags sélectionne exactement les entités par leur libellé unique ; tag_missing sélectionne les prods sans association commune. La recherche textuelle et celle des options gardent leur tolérance de casse/accents. Les paramètres historiques restent disponibles. Le moteur de session/origine protège le PATCH inchangé.

Les cadres Paper BPM, tonalités et listes sont fixes ; seules les listes prévues défilent. Le sous-menu musical utilise la couche supérieure native avec focus initial et fermeture prioritaire par Échap. Les modifications des contrôles ne recréent pas l’audio. Le serveur de recette accepte BEAT_M_TEST_FRONTEND pour servir un build isolé avant de publier les fichiers de l’interface locale.

## Gestion et historique du vocabulaire (#81)

La migration6 ajoute catalog_tag_names : libellé binaire unique, tag_id référencé (NULL après retrait) et identity alloué. Les anciens noms se résolvent vers le tag courant ; les retraits bloquent les PATCH obsolètes, y compris via styles/moods. Le maximum des identités mémorisées garantit qu’une suppression ne recycle pas un identifiant. Les lignes historiques et médias restent intacts à la migration, sauvegardée et transactionnelle.

GET /api/catalog/tags retourne les entités et compteurs. PATCH/DELETE par ID reçoivent expected_label pour refuser une mutation concurrente ; les noms réservés/collisions restent explicites (409). Le changement central archive les origines des prods concernées avant renommage/suppression. Une recréation volontaire est autorisée uniquement via MetadataUpdate.recreate_tags, sous-ensemble des tags envoyés avec la fiche. L’entité et les associations sont créées au Save dans la transaction existante ; aucun nouvel endpoint de création immédiate.

Le sélecteur utilise Floating et transmet les choix directement au brouillon parent, sans confirmation intermédiaire. Les changements centraux traversent Shell pour rafraîchir catalogue/filtres et les fiches en lecture ; un brouillon garde ses valeurs jusqu’à Save/Annuler. Les requêtes obsolètes ne recréent pas un tag retiré. La rubrique Tags utilise des zones de dimensions constantes ; les mutations bloquent sa fermeture pendant l’écriture, gardent les erreurs/saisies et restituent le focus. Le lecteur demeure monté.

## Finitions et contrôles de lecture (#82)

Les propriétés CSS enregistrées --nav-width/--detail-width interpolent les colonnes et leurs dépendants sur200 ms. Le navigateur retargete la transition depuis sa valeur calculée courante ; aucune boucle JS ne remonte le lecteur. Le mode réduit supprime ces transitions. Le sélecteur de disposition anime uniquement son fond décoratif sur180 ms.

RangeControl conserve un input range natif transparent pour les interactions et peint une piste/poignée dans un cadre indépendant des métriques natives. Les plages restent contrôlées par le temps/volume réels de l’audio existant ; Home/End choisissent min/max. Les décorations sont exclues de l’arbre accessible et le focus est matérialisé sur le cadre. Le volume utilise des positions fixes qui contiennent toute la poignée et le mute ; aucun overflow caché ne sert à dissimuler des contrôles.

KeyPicker mesure l’espace sous/au-dessus du contrôle pour placer sa liste, plafonnée à184 px. Redimensionnement et défilement repositionnent la liste sans changer le cadre du sélecteur. Aucun changement de données, API, dépendance ou migration.


## Préparation à la publication (#86)

Aucun changement de frontière d’exécution, d’API, de schéma ni de média. Licence MIT et métadonnées alignées, secrets et registres locaux exclus de Git, politique SECURITY et audit public documentés. Les actions CI sont fixées par SHA et le checkout ne persiste pas d’identifiants ; Dependabot propose mensuellement leurs mises à jour. Le workflow reste manuel, sans nouvelle exécution hébergée. Voir [audit et limites](security/public-readiness.md).


## Mes sons — cadrage avant implémentation (#11 / #95)

Le [contrat validé](design/mes-sons.md) prévoit une entité morceau et une relation facultative vers une seule prod, tags directs vers le catalogue commun et héritage calculé, deux textes distincts, dates et mode de cover propre/hérité. Aucune table ni API ajoutée par ce cadrage. Le lot socle devra définir les références MP3 propres au poste, le contrat atomique et sa migration sauvegardée avant de coder. La galerie/fiche étendra le lecteur persistant aux deux types ; texte, tags et image restent dans l’unique brouillon jusqu’au Save, hors action explicite immédiate de l’état depuis une carte. Cette action doit respecter la garde de brouillon. Les images personnelles seront locales, bornées et portables ; aucun endpoint de média à chemin libre. Aucune infrastructure de compte/cloud ni schéma numéroté prématurément.

## Contrat du socle Mes sons (#96)

Le schéma7 ajoute songs : UUID, titre, état obligatoire choisi, favori, dates création/sortie optionnelles, ajout UTC, prod facultative et révision optimiste. Une référence audio interne est relative ; une référence externe est un UUID opaque, lié dans song-files.sqlite3 à côté des préférences du poste, jamais dans le catalogue portable. Les chemins externes ne voyagent pas avec la bibliothèque. La sélection native produit une autorisation éphémère, bornée et attachée à la bibliothèque ; aucune API n'accepte un chemin libre. Le registre externe conserve l'identité disque/fichier et refuse un remplacement non sélectionné. Un fichier absent peut être reconnecté sous le même UUID de morceau.

Les bindings externes immuables sont préparés avant la transaction du catalogue ; seul le binding référencé par une ligne de morceau validée est utilisable. Un échec du catalogue conserve l'ancienne ligne/référence et nettoie le nouveau binding si possible ; un éventuel binding orphelin ne permet aucun accès par l'API. Les modifications exigent la révision attendue et ne changent que les champs fournis. Ce lot livre le moteur/API uniquement ; interface, tags, textes et cover personnelle restent dans97–100. Pas de migration de la bibliothèque personnelle au cours des tests.

Les anciens bindings externes restent disponibles pour les sauvegardes du catalogue ; ils ne sont accessibles par média qu’avec une référence de morceau de la même bibliothèque. Le registre du poste ne voyage pas avec le catalogue et doit être conservé pour retrouver ces liens sur ce Mac. La sélection est valable cinq minutes, limitée à32 en attente et consommée seulement après succès. PATCH exige expected_revision et refuse les champs inconnus. Routes : POST /api/songs/pick-file, GET/POST /api/songs, GET/PATCH /api/songs/{id}, GET audio, POST reveal, GET /api/beats/{id}/songs paginé. L’état initial est fourni explicitement. Les dates n’ont pas d’ordre artificiellement imposé.


## Mes sons — interface livrée (#97)

Le [lot interface](design/97-mes-sons-interface.md) active la galerie Mes sons, la fiche réservée à droite, les liens inverses et le lecteur partagé. Le moteur #96 est réutilisé sans migration supplémentaire : projection de la pochette/titre de prod et filtres/tri paramétrés ajoutés à GET songs. L'état de carte utilise un PATCH ciblé avec révision ; la fiche garde un Save unique et une garde de brouillon. Les tags, textes et cover personnelle restent dans #98–100, parent #11 ouvert.


## Mes sons — catalogue commun et héritage (#98)

Le schéma8 ajoute song_catalog_tags, relations directes par identifiants avec position et suppression des associations en cascade. La migration sauvegardée ne déplace aucun média. Les tags hérités sont calculés depuis la relation songs.beat_id actuelle. Les projections liste/détail exposent une union dédupliquée {id,label,direct,inherited}, chargée par lot pour la page. La fiche de prod ajoute catalog_tags par identifiants pour l’aperçu d’un changement de prod.

Créer/modifier un son reçoit tag_ids, new_tags et recreate_tags dans la transaction de sauvegarde existante. Les champs omis restent intacts. Un identifiant supprimé déclenche un conflit, même si le libellé a été recréé ; nouveaux libellés et alias utilisent le registre commun de #81. La validation tardive annule aussi titre, révision, créations et associations ; une référence de fichier préparée est nettoyée et la sélection reste réutilisable. Les protections de session/Origin et la concurrence optimiste restent appliquées.

GET songs recherche titre et tags normalisés ; tag_ids répétés se combinent en OU (avec tag_missing), les autres catégories en ET, avant pagination. GET catalog/tags conserve beat_count et ajoute song_count distinct, calculé par union directe/héritée. Aucun compteur implicite tous objets. Le sélecteur de la fiche ne persiste rien avant Save. Renommages/suppressions globaux rechargent les vues en lecture ; les brouillons en édition restent protégés. Le cadre des groupes et du + demeure fixe, et le lecteur reste monté. Le repli de largeur de Mes sons évite un défilement horizontal automatique au focus à1024 px sans changer le repli de la bibliothèque Prods. Voir [contrat et vérifications](design/98-song-tags.md).


## Mes sons — textes et lecture agrandie (#99)

Le schéma9 ajoute notes et lyrics non nuls, vides par défaut. La migration sauvegardée ne modifie ni relations ni fichiers. SongCreate/Patch valident50 000 unités UTF-16 par champ, normalisent les retours CRLF/CR en LF, préservent espaces/lignes vides et refusent contrôles non lisibles/surrogates isolés. Les champs omis restent intacts ; null est refusé et une chaîne vide efface volontairement le texte. Le détail et Save exposent les textes, les listes gardent leur projection courte. L’enregistrement et la révision restent dans la transaction commune, y compris les tags et la référence audio. Les erreurs422 exposent seulement loc/type/msg sans saisies brutes, afin de gérer aussi les surrogates JSON invalides sans échec d’encodage en réponse.

SongDetails conserve un seul brouillon et un formulaire d’informations monté. SongDescription pilote uniquement rubrique, sélection et positions de lecture ; ses textarea contrôlés reçoivent les valeurs du brouillon parent. La fenêtre agrandie reste hors du formulaire HTML pour que sa fermeture ne puisse pas soumettre implicitement le Save. Elle réutilise le cycle Modal natif (fond immobile, Échap/clic extérieur, restitution du focus). Sa consultation bloque une navigation extérieure automatique ; elle ne coupe pas le lecteur. Seul l’indicateur des onglets bouge sur160ms, immédiatement en mouvement réduit. Bloc et zones de texte gardent leurs dimensions, polices, padding et bordures entre lecture/édition/attente/erreur/succès. Voir [références et recette](design/99-song-text.md).


## Mes sons — images portables et transaction commune (#100)

Le schéma10 ajoute song_artwork (clé de son et BLOB PNG ≤2 Mio), avec sauvegarde et transaction de migration existantes. La sélection native Mac lit un JPEG/PNG borné sans exposer son chemin ; Pillow valide et réencode les pixels après orientation, supprime les métadonnées et borne dimensions/poids. Aucun staging sur disque. POST/PATCH songs reçoit cover (omis : conserver ; null : hériter ; base64 : personnel), validé avant préparation des références et écrit dans la même transaction que notes, tags et métadonnées. Rollback conserve toutes les anciennes valeurs et nettoie un éventuel nouveau binding MP3 selon le mécanisme existant.

GET songs expose cover_source, beat_artwork_url et artwork_url effectif ; un EXISTS évite de charger les BLOB dans les listes. GET /api/songs/{UUID}/artwork ne lit aucun chemin et sert seulement le BLOB, MIME PNG/nosniff/no-store. La pochette de prod reste indépendante. Le brouillon frontend porte l’image en mémoire ; Save actualise cartes/fiche/lecteur par le flux existant sans toucher à la source audio. Sélecteur et menu respectent blocage de navigation et restitution du focus après réactivation du bouton. Voir [contrat, bornes et vérifications](design/100-song-cover.md).


## Coupe du blanc avant publication (#145)

Quand l’option est active, yt-dlp conserve aussi la source (`--keep-video`) dans le staging. `leading_silence.trim` décode ses 10 premières secondes en WAV 16 bits, cherche le premier échantillon au-dessus de −70 dBFS et réencode la source depuis ce point moins 3 ms, avec un fondu d’entrée sur cette marge. Le MP3 complet de yt-dlp, déjà vérifié, est publié si rien n’est à couper, si la conversion échoue ou si la durée obtenue s’écarte de plus de 0,2 s de la durée attendue. La durée enregistrée est celle du fichier publié. L’option `trim_leading_silence` vit dans `preferences.json`, lue au début de chaque téléchargement ; GET et PUT `/api/import-settings`. Le FFmpeg embarqué ajoute l’encodeur `pcm_s16le` et le filtre `afade`.


## Métadonnées marchandes hors du chemin critique (#10)

Migration11 : marketplace_enrichments, résultat filtré/cache par prod et empreinte de sources. Un worker dédié démarre après la publication audio ; enrichissement existant via POST /api/beats/{UUID}/enrichment et lecture du cache via GET. GET imports ajoute des états/révisions d’enrichissement des imports récents pour rafraîchir les cartes sans rouvrir leurs fiches. La fiche protège les brouillons contre une arrivée tardive.

Adaptateurs Jake B HTML ciblé et BeatStars /beat → point de lecture public avec identifiant vérifié. HTTP borné, hôtes/chemins/redirections validés, DNS public épinglé et TLS, pas de proxy/cookie. Une seule tâche,3 liens et20s maximum (DNS système), attente socket4s et fermeture active sur arrêt ; relance temporisée60s. Aucun média ou sous-document téléchargé. La transaction finale revérifie lien et corrections ; remplissage vide seulement, propositions avec provenance, dates distinctes. Le Save courant peut accepter des propositions validées par le cache et mémorise les crédits de collaborateurs comme preuve pour leurs profils distincts. Les autres éditions et protections de tags restent appliquées. Aucun fichier déplacé/renommé ; voir [contrat et recette](design/10-marketplace-metadata.md).

## Analyse audio hors du chemin critique (#143)

Un worker dédié traite les demandes inscrites dans `field_provenance.audio_analysis`, sans migration. FFmpeg décode vers un fichier temporaire hors de la bibliothèque ; NumPy, nouvelle dépendance, calcule l’estimation. Elle attend la fin de la lecture de la page de vente. La transaction finale relit la prod et n’écrit le BPM que s’il est vide ou déjà estimé. `key_choice.settle_keys` recalcule la tonalité et `second_key` après chaque source : les tonalités publiées passent devant l’audio, qui départage seulement deux publications contradictoires. GET imports expose le nombre d’analyses en attente et une révision pour rafraîchir les cartes ; la fiche ouverte relit sa prod tant que l’analyse est en attente. NumPy seul évite les plus de 200 Mo de dépendances de librosa dans l’application Mac. Voir [contrat et mesures](design/143-analyse-audio.md).
