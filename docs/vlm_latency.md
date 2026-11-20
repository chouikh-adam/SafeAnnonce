# Latence et qualité OCR / VLM — Phase A3

> Mesures faites avant tout code V2A, avec `qwen2.5vl:3b` sur Ollama 0.40.16, CPU sans CUDA.
> Deux campagnes : (1) diagnostic initial en JSON, images 768 px, 64 tokens ; (2) campagne hybride retenue, images 512 px, sortie libre ≤120 tokens, OCR Tesseract en priorité.

## Campagne 1 — diagnostic initial (avant arbitrage)

3 images Pillow 768×512, `format=json`, `num_predict=64`, `num_ctx=768`, `temperature=0`.

| Image | Latence | Tokens prompt | Tokens générés | Mémoire avant / pic / après | Qualité |
|---|---:|---:|---:|---:|---|
| `annonce_voiture.jpg` | 136 210 ms | 1133 | 55 | 3772 / 3772 / 3758 Mo | texte correct |
| `conversation_acompte.jpg` | 122 210 ms | 1133 | 47 | 3827 / 3827 / 3799 Mo | texte correct |
| `capture_logement.jpg` | 118 509 ms | 1133 | 50 | 3868 / 3868 / 3841 Mo | texte correct |

- Médiane 122 210 ms, p95 134 382 ms, max 136 210 ms.
- Mémoire pic ~3,8 GiB (somme des `WorkingSet64` de `ollama` et `llama-server`, échantillonnée toutes les 250 ms).
- Première requête >120 s : blocage signalé, puis arbitrage demandé à l’utilisateur.

## Décision utilisateur

Options 4 + 1 retenues : **OCR prioritaire + VLM seulement si besoin**, image réduite à **512 px côté long**, sortie libre courte (≤120 tokens), structuration ensuite par le code. Appels VLM limités à **1 par demande** par défaut.

## Installation OCR

- `winget install --id tesseract-ocr.tesseract --exact` : Tesseract **5.5.3.20260724** installé.
- `fra.traineddata` officiel ajouté, avec `eng` et `osd`, dans `C:\Users\user\tessdata` car l’écriture dans `C:\Program Files\Tesseract-OCR\tessdata` est refusée sans élévation.
- Le code utilisera `--tessdata-dir C:\Users\user\tessdata` et `-l fra+eng`.

## Campagne 2 — OCR seul, images 512 px

Prétraitement : niveaux de gris, contraste ×1,6, agrandissement ×2 avant OCR, `--psm 6`.

| Image | Latence OCR | Qualité observée |
|---|---:|---|
| `annonce_voiture_512.jpg` | 905 ms | `120000` trouvé, `VOITURE` lu `Vn` (1/2) |
| `conversation_acompte_512.jpg` | 698 ms | ni `300` ni `VISITE` (0/2) |
| `capture_logement_512.jpg` | 728 ms | ni `3500` ni `LOGEMENT` (0/2) |

Qualité mauvaise : les images de test utilisent la police minuscule par défaut de Pillow, encore dégradée par la réduction à 512 px. Ce n’est pas une preuve d’échec de Tesseract sur de vraies captures ; la Phase C devra générer des images avec une police grande et vérifier la qualité OCR avant de les accepter dans le jeu de données.

## Campagne 2 — VLM à froid, images 512 px, ≤120 tokens

`keep_alive=0s` avant chaque appel pour forcer un chargement à froid.

| Image | Latence | Tokens prompt | Tokens générés | Qualité observée |
|---|---:|---:|---:|---|
| `annonce_voiture_512.jpg` | 137 788 ms | 1142 | 41 | `120000` trouvé ; affirme à tort « page vierge » (1/2) |
| `conversation_acompte_512.jpg` | 131 233 ms | 1142 | 38 | aucun mot-clé, « chiffres difficilement lisibles » (0/2) |
| `capture_logement_512.jpg` | 136 725 ms | 1142 | 27 | `3500` trouvé ; `LOGEMENT` manquant (1/2) |

## Campagne 2 — VLM à chaud, images 512 px, ≤120 tokens

`keep_alive=5m`, 3 appels successifs après le dernier appel froid.

| Image | Latence | Tokens prompt | Tokens générés | Qualité observée |
|---|---:|---:|---:|---|
| `annonce_voiture_512.jpg` | 137 423 ms | 1142 | 41 | identique au froid (1/2) |
| `conversation_acompte_512.jpg` | 120 476 ms | 1142 | 38 | identique au froid (0/2) |
| `capture_logement_512.jpg` | 116 539 ms | 1142 | 27 | identique au froid (1/2) |

- Médiane à chaud : **120 476 ms**. Le seuil d’alerte de 90 s est donc **dépassé**.
- La réduction 768 → 512 px et la sortie libre n’ont **pas** réduit la latence : Ollama compte toujours **1142 tokens prompt** pour l’image. Le postulat « 512 px ⇒ ~500 tokens » était faux ici.
- Le VLM local n’est pas fiable pour lire du texte fin et produit des descriptions contradictoires (« page vierge » alors que des chiffres sont reconnus). Cela confirme l’architecture OCR-first.
- Le budget global de 60 s par demande **n’est pas respecté** dès qu’un appel VLM est nécessaire. Il sera tracé comme tel dans le rapport final ; seul le chemin OCR seul respecte le budget mesuré (~1 s sur ces images).

## Conséquences pour la Phase C et au-delà

- Générer les images synthétiques avec une grande police et valider la qualité OCR avant intégration.
- Garder 1 appel VLM maximum par demande, et seulement sur décision déterministe : OCR vide/faible ou photo d’objet sans texte exploitable.
- Ne pas implémenter le backend distant : le proposer uniquement comme option de démonstration, avec accord explicite requis.
