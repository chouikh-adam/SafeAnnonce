
## Campagne V2A — pipeline réel sur 5 images synthétiques

- Exécutée le 2026-11-30 11:26 avec `qwen2.5vl:3b`, OCR Tesseract, image VLM 512 px, `num_predict=120`, 1 VLM max par demande.
- Ce ne sont pas des photos réelles : ce sont les images synthétiques du jeu V2A. Le VLM, lui, est le vrai modèle local.

| Image | Mots-clés | OCR ms | VLM ms | Total ms | Tokens prompt | Tokens générés | Taille VLM | Doublons |
|---|---|---:|---:|---:|---:|---:|---|---:|
| capture_voiture_prix | 2/2 | 2039 | 0 | 40599 | - | - | - | 1 |
| conversation_acompte | 2/2 | 1911 | 0 | 41362 | - | - | - | 0 |
| photo_compteur | 1/1 | 1780 | 110142 | 148323 | 1097 | 24 | 512x384 | 1 |
| photo_voiture | n/a | 1761 | 98036 | 140906 | 1096 | 14 | 512x384 | 3 |
| photo_appartement | n/a | 1738 | 97649 | 1025561 | 1097 | 9 | 512x384 | 2 |

### Observations brutes

- `capture_voiture_prix` : ocr: VOITURE D'OCCASION PRIX: 48000 DH Contact WhatsApp fictif
- `conversation_acompte` : ocr: MESSAGERIE Versez 300 DH avant la visite
- `photo_compteur` : vlm: Sur la photo, on peut observer le numéro de compteur, qui est "123456".
- `photo_voiture` : vlm: Je ne peux pas voir une photo de voiture dans cette image.
- `photo_appartement` : vlm: Je ne peux pas voir la photo.

- Qualité observée : l’OCR reste fiable sur les grandes polices générées ; le VLM est sollicité uniquement sur les photos d’objets.
- Le chemin VLM reste très au-delà de l’objectif 60 s ; aucune mesure de cette campagne ne doit être présentée comme une garantie.
