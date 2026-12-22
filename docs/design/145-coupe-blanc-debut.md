# Coupe du blanc au début des prods

## Mesures

Relevé en lecture seule du 22 décembre 2026 sur les 23 MP3 d’une bibliothèque réelle, premier échantillon au-dessus de −70 dBFS :

- 17 prods commencent par 25 à 194 ms de blanc, le plus souvent entre 25 et 50 ms ;
- 6 prods commencent en moins de 7 ms ;
- chercher le premier échantillon non nul ne suffit pas : 10 fichiers ont déjà un signal non nul à l’échantillon 0, dont 4 suivis de plus de 20 ms de blanc.

Cinq imports réels, sans puis avec la coupe :

| Vidéo | Blanc avant | Blanc après |
|---|---|---|
| `v-I43NgSc9k` | 89,2 ms | 3,1 ms |
| `t3IiUZwdm7g` | 85,1 ms | 3,0 ms |
| `a5D5BIseDZA` | 33,3 ms | 3,0 ms |
| `9u8Dy7j_7No` | 32,1 ms | 3,1 ms |
| `dHggfGqUuTk` | 0 ms | 0 ms, fichier non coupé |

## Choix

- Seuil de −70 dBFS : au-dessus des résidus de compression, sous ce qui s’entend.
- Marge de 3 ms avec fondu : l’attaque reste intacte et le fichier ne démarre pas sur un saut.
- Fenêtre de 10 s : sans son trouvé dans cette fenêtre, rien n’est coupé.

## Limites

- Le premier son n’est pas toujours le premier temps : une levée ou une ambiance reste devant.
- Le MP3 contient un délai d’encodage, déclaré dans son en-tête. Un logiciel qui ignore cette information ajoute environ 25 ms.
