# Similarité d’images V2B

- Jeu : 43 images synthétiques, 6 paires doublons annotées.
- Index CLIP : collection `safeannonce_v2_images`, version `d9cc4ce9da9f4b18d5fc1237a5e2dc911195bf28b1cf258aa347ac9b5a91e835`, 43 images.
- Modèles : images `sentence-transformers/clip-ViT-B-32`, texte `sentence-transformers/clip-ViT-B-32-multilingual-v1`.
- Mémoire RSS observée aux points de contrôle : 1.67 GiB (valeur ponctuelle, pas un pic continu).
- Encodage image : 59611 ms ; chargement encodeur texte : 5534 ms.

## Comparaison

| Méthode | Seuil / règle | Précision | Rappel | TP | FP | FN |
|---|---|---:|---:|---:|---:|---:|
| pHash seul | Hamming ≤ 17 | 28% | 83% | 5 | 13 | 1 |
| CLIP seul | cosinus ≥ 0.97 | 55% | 100% | 6 | 5 | 0 |
| pHash + CLIP | pHash ET cosinus ≥ 0.97 | 50% | 83% | 5 | 5 | 1 |

## Recherche texte → image

| Requête | Top 5 |
|---|---|
| voiture | photo_voiture_c (0.287), photo_voiture (0.286), photo_voiture_b (0.286), duplicate_photo_voiture_b (0.285), duplicate_photo_voiture (0.281) |
| voiture rouge | photo_voiture (0.269), photo_voiture_c (0.267), photo_voiture_b (0.266), duplicate_photo_voiture_b (0.265), duplicate_photo_voiture (0.263) |
| location appartement | capture_logement_recu (0.266), duplicate_logement_sahara (0.263), capture_logement (0.263), capture_logement_sahara (0.262), photo_appartement (0.257) |
| téléphone | capture_telephone_prix (0.281), capture_telephone_orbit (0.280), capture_telephone_luna (0.270), capture_telephone_nova (0.268), duplicate_telephone_nova (0.258) |

## Limites

- Les seuils CLIP et combinés sont choisis sur ces 43 images synthétiques par F1 maximum, départage par précision : ce n’est pas une garantie hors distribution.
- Les faux positifs pHash proviennent surtout de fonds et formes synthétiques proches.
- La requête `voiture rouge` retrouve des voitures mais pas la couleur : les images générées ne sont pas rouges et le modèle ne respecte pas cet adjectif ici.
- `voiture` permet de vérifier que l’alignement catégoriel texte→image reste plausible sur le jeu synthétique.
- Aucun réglage n’a été effectué sur `eval/heldout_questions.yaml`.
