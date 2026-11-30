# Similarité d’images V2A

- Jeu : 43 images synthétiques, 6 paires doublons annotées.
- pHash : 16×16 bits, seuil Hamming ≤ 17 (réglé sur ce jeu).
- pHash seul : précision **28%** (5 TP, 13 FP), rappel **83%** (1 FN).

## Paires détectées

| Image A | Image B | Distance | Groupe attendu |
|---|---|---:|---|
| capture_voiture_prix | duplicate_capture_voiture | 16 | oui |
| capture_voiture_atlas | duplicate_capture_atlas | 12 | oui |
| capture_logement_sahara | duplicate_logement_sahara | 16 | oui |
| photo_compteur | photo_compteur_c | 16 | non |
| photo_voiture | photo_voiture_b | 12 | non |
| photo_voiture | photo_voiture_c | 4 | non |
| photo_voiture | duplicate_photo_voiture | 14 | oui |
| photo_appartement | photo_appartement_b | 10 | non |
| photo_appartement | photo_appartement_c | 10 | non |
| photo_compteur_b | photo_carte_grise | 16 | non |
| photo_voiture_b | photo_voiture_c | 10 | non |
| photo_voiture_b | duplicate_photo_voiture | 14 | non |
| photo_voiture_b | duplicate_photo_voiture_b | 12 | oui |
| photo_voiture_c | duplicate_photo_voiture | 14 | non |
| photo_voiture_c | duplicate_photo_voiture_b | 16 | non |
| photo_appartement_b | photo_appartement_c | 10 | non |
| photo_tablette | photo_carte_grise | 4 | non |
| duplicate_photo_voiture | duplicate_photo_voiture_b | 8 | non |

## Limites mesurées

- CLIP seul : **non mesuré**. Le téléchargement des deux modèles a dépassé la limite de 15 minutes fixée par l’utilisateur ; le repli pHash seul a été appliqué.
- pHash + CLIP combinés : **non mesuré**, pour la même raison.
- Recherche texte → image (`voiture rouge`) : **non testée** sans encodeur texte CLIP multilingue.
- Mémoire CLIP : **non mesurée**. La mémoire du chemin OCR a été mesurée séparément dans `docs/vlm_latency.md`.
- Le seuil pHash est calibré sur 11 images synthétiques : ce n’est pas une garantie sur des captures réelles.
