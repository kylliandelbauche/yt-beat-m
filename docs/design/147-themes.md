# Thèmes de couleurs (#147)

## Comportement

**Réglages → Thèmes** liste seize thèmes avec leurs pastilles. En choisir un l'applique aussitôt. Quatre couleurs se règlent ensuite une à une : fond, panneaux, texte, accent. Le sélecteur propose un carré (saturation et luminosité), une barre de teinte et le code hexadécimal.

Les versions claire et sombre d'un thème ont chacune leurs couleurs. Les modifications restent attachées au thème : en essayer un autre ne les efface pas. **Rétablir les couleurs d'origine** ne concerne que la version affichée.

## Quatre rôles

L'interface utilise seize couleurs. Douze se calculent à partir des quatre rôles : texte secondaire, bordures, survols, sélection, ombres, erreurs. Les calculs sont dans `frontend/src/themes.ts`.

Sobre, Lin, Sauge et Brume gardent les valeurs exactes de Paper (#78). Une modification n'y recalcule que les couleurs qui en dépendent.

## Lisibilité

Les douze nouveaux thèmes respectent un contraste de 4,5 pour 1 (WCAG, texte courant) pour le texte, l'accent, le texte secondaire et les erreurs, sur chaque surface. Un message prévient quand une couleur choisie fait passer le texte ou l'accent sous ce minimum. Il n'empêche pas le choix.

Le texte secondaire de Sobre, Lin, Sauge et Brume descend à 3,9 sur une ligne sélectionnée. Ces valeurs validées ne sont pas modifiées.

## Enregistrement

Le moteur de bureau ouvre un port libre à chaque lancement, et le stockage du navigateur dépend du port : le thème choisi était perdu à la fermeture. Il est maintenant dans `preferences.json`, à côté du dossier de bibliothèque (`GET` et `PUT /api/appearance`). Seules les couleurs modifiées sont enregistrées. En mode navigateur, l'ancien choix est repris tant que rien n'est enregistré.
