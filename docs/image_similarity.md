# Similarité d’images V2A

- Jeu : 11 images synthétiques, 2 paires doublons annotées.
- pHash : 16×16 bits, seuil Hamming ≤ 17 (réglé sur ce jeu).
- pHash seul : précision **100%** (2 TP, 0 FP), rappel **100%** (0 FN).

## Paires détectées

| Image A | Image B | Distance | Groupe attendu |
|---|---|---:|---|
| capture_voiture_prix | duplicate_capture_voiture | 16 | oui |
| photo_voiture | duplicate_photo_voiture | 14 | oui |

## Limites mesurées

- CLIP seul : **non mesuré**. Le téléchargement des deux modèles a dépassé la limite de 15 minutes fixée par l’utilisateur ; le repli pHash seul a été appliqué.
- pHash + CLIP combinés : **non mesuré**, pour la même raison.
- Recherche texte → image (`voiture rouge`) : **non testée** sans encodeur texte CLIP multilingue.
- Mémoire CLIP : **non mesurée**. La mémoire du chemin OCR a été mesurée séparément dans `docs/vlm_latency.md`.
- Le seuil pHash est calibré sur 11 images synthétiques : ce n’est pas une garantie sur des captures réelles.
