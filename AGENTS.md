# Instructions du projet

Lire `docs/product.md`, `docs/architecture.md` et l'issue concernée avant une modification substantielle. Ne pas élargir le MVP sans le consigner. Utiliser une branche et une PR liée à l'issue ; vérifier avant de fusionner.

## Suivi demandé par l'utilisateur

- Kanban GitHub : https://github.com/users/kylliandelbauche/projects/2 ; statuts Open → In progress → In review → Done. Closed signifie fermé sans livraison. Une issue livrée est fermée comme completed et son statut projet devient Done.
- Au début d'une issue, lancer `python3 scripts/worklog.py start NUMERO`. Au passage en revue, actualiser le statut. À la fin, lancer `python3 scripts/worklog.py finish NUMERO --publish` pour inscrire temps et tokens dans un commentaire de l'issue. Mentionner le périmètre réellement mesuré et les vérifications dans ce commentaire.
- Les compteurs de tokens proviennent uniquement de la télémétrie locale de cette conversation : différence entre deux relevés, entrées incluant le cache et sorties ; le raisonnement est un sous-ensemble des sorties. Ne pas additionner les sous-ensembles deux fois. Ce ne sont ni une facture ni une conversion en pourcentage d'abonnement. Si absent, réinitialisé ou incohérent, écrire « non disponible » et expliquer.
- Le temps est du temps écoulé entre début et fin du segment, comprenant outils et attente de CI ; ce n'est pas du temps humain actif. Les opérations communes de préparation peuvent être consignées à part.
- À chaque fin de tâche dans le chat, consulter `get_usage_limits` et indiquer les pourcentages restants pour chaque fenêtre disponible (5 heures et semaine actuellement). Ces quotas sont partagés par le compte, pas propres à cette issue. Si la lecture échoue, dire que le relevé est indisponible ; ne pas réutiliser un ancien relevé comme s'il était actuel.
- Ne jamais publier les journaux de conversation, jetons, chemins personnels ou autres données d'authentification. Seuls les compteurs agrégés et les dates de mesure peuvent être publiés.

## Compte rendu de fin de tâche

Après une issue, répondre brièvement, point par point : **Fait** (changements concrets), **À savoir** (seulement les problèmes ou limites utiles), **Suite** (une prochaine étape précise), puis **Quotas**. Garder les détails techniques et les étapes de CI dans la PR ou l’issue ; ne pas raconter chaque attente dans le chat. Traiter une issue à la fois.

## Notation musicale

Afficher et éditer les tonalités en notation anglaise : A–G, #/b, minor/major (exemples : E minor, Ab minor). Reconnaître aussi les libellés français dans les sources et à la saisie, puis normaliser. Ce choix utilisateur remplace la notation française illustrée dans Paper.

## Stabilité visuelle demandée par l’utilisateur

Les changements d’état d’un composant (lecture, édition, chargement, sauvegarde, succès, erreur) doivent conserver les dimensions et positions du contenu et des actions. Utiliser un emplacement réservé ou une confirmation hors du flux ; ne pas insérer un message qui décale la page. Préserver aussi le focus et la lecture audio. Vérifier la géométrie du contenu et des boutons sur ordinateur et petite fenêtre, au-delà du seul aspect des boutons.

## Vérification

Décision du25 novembre2026 : après #130, l’utilisateur demande le prototype Windows (#132). Construire et vérifier son installateur sur un runner Windows standard est autorisé ; conserver Checks sur Ubuntu et traiter les issues l’une après l’autre. Cette demande remplace le report de Windows pour cette tranche. Distinguer installation/démarrage/API automatisés de l’écoute physique, des dialogues natifs et du DAW à confirmer sur le poste utilisateur.

Priorité utilisateur du 29 octobre 2026 : valider le parcours essentiel sur Mac, puis développer Beatmakers (#62) et Mes sons (#11), une issue à la fois. Windows et le lanceur à double-clic sont reportés ; leur recette ne bloque plus ces développements. Conserver les chemins portables et le code compatible existant sans chantier Windows supplémentaire.

Vérifier les garanties utiles : persistance, chemins portables, migrations, reprise d'import, protection de l'API locale et lecture. Réutiliser les contrôles déjà réussis ; compléter uniquement les garanties affectées ou encore non vérifiées. La recette Mac distingue les contrôles du navigateur et du moteur de l'écoute physique et de l'utilisation dans le logiciel de musique, à confirmer par l'utilisateur.

Décision du 28 novembre 2026 (#134) : l’installateur Windows doit inclure FFmpeg, ffprobe et Node. Une compilation croisée des outils depuis leurs sources sur Ubuntu standard est autorisée, avec versions/empreintes figées, notices et sources correspondantes dans le paquet. Vérifier Diagnostic et conversion MP3 avec PATH minimal ; ne pas demander de modification du PATH utilisateur. Le périmètre Mac reste inchangé.

Décision ultérieure du 28 novembre 2026 : ne plus lancer de VM ou runner Windows pour tester, y compris sur GitHub. Cette instruction remplace les autorisations de tests Windows ci-dessus. Le workflow Windows est manuel et désactivé côté GitHub ; aucun nouveau lancement sans demande explicite de l’utilisateur. Conserver les vérifications locales/Ubuntu et les résultats Windows déjà obtenus, sans les relancer.

Décision du 27 décembre 2026 (#151) : l’utilisateur travaille sur Windows et autorise la réactivation du workflow Windows pour la mise à niveau 0.1.5, avec autant de lancements que nécessaire, puis sa désactivation. Hors de #151, la décision du 28 novembre s’applique toujours.

## Budget GitHub Actions

Décision utilisateur du 3 novembre 2026, qui remplace la restriction manuelle du 29 octobre : le dépôt étant public, la CI applicative est automatique sur les PR vers main (Dependabot compris) et les push sur main, sur un runner standard ubuntu-latest. Le job conserve le nom stable Checks et un runner de repli pour les événements sans inputs. Ne pas remettre ces déclenchements en mode exclusivement manuel.

Le lancement manuel reste disponible, Linux par défaut et Mac en option pour un besoin spécifique. Garder les validations locales pertinentes et les consigner dans la PR ; éviter les relances hébergées redondantes. Les analyses automatiques CodeQL en configuration par défaut sur runners standards restent autorisées. Aucun changement de facturation ni runner payant n'est autorisé par cette décision.

Pour exiger Checks dans la protection de main : fusionner d'abord la modification du workflow, vérifier une exécution réussie, puis guider l’utilisateur pour ajouter lui-même ce contrôle obligatoire. L'agent vérifie le résultat en lecture seule ; il ne modifie pas cette protection.
