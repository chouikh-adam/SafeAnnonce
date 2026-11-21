# Résultats V2A — multimodal local

> **AVERTISSEMENT** : ces métriques ont été obtenues avec un **VLM factice** (`FakeVisualBackend`). Elles mesurent l’OCR, le RAG et l’orchestration, **pas** la qualité ni la latence du VLM réel. Voir `docs/vlm_latency.md` pour les mesures avec le vrai modèle.

- Généré le : 2026-11-21 09:35
- Questions : 8 | modèle texte : `qwen2.5vl:3b` | vision : `FakeVisualBackend`
- Prompts : answer `510080d1e3f2` / evidence `d00506d9d44c` / visual `90523900ae0c`
- Appels modèle max observés : 2/6 | appels VLM max : 1/1

## Métriques

- Statuts attendus respectés : **100%**.
- Signaux visuels et doublons attendus présents : **100%**.
- Mots-clés présents dans la réponse ou l’OCR : **100%** sur 7 questions avec mots-clés.
- Citations valides et sans document réservé : **100%**.
- Latence de bout en bout : médiane **12629 ms** | p95 **16654 ms** | max **16654 ms**.
- OCR cumulé médian : **2165 ms** ; VLM factice exclu du temps réel.
- Statuts : answered=8.

## Détail

| # | Statut | Visuel attendu | VLM | ms |
|---|---|---|---:|---:|
| v2a_01 | answered | OK | 0 | 16654 |
| v2a_02 | answered | OK | 0 | 10427 |
| v2a_03 | answered | OK | 0 | 13280 |
| v2a_04 | answered | OK | 0 | 12024 |
| v2a_05 | answered | OK | 1 | 9980 |
| v2a_06 | answered | OK | 1 | 16621 |
| v2a_07 | answered | OK | 0 | 11793 |
| v2a_08 | answered | OK | 0 | 13234 |

## Limites

- Le backend VLM est factice ici pour respecter le budget 60 s ; les latences réelles sont dans `docs/vlm_latency.md`.
- Le chemin VLM réel reste mesuré à 116–138 s sur CPU : l’objectif global 60 s n’est pas respecté pour ce chemin.
- CLIP n’a pas été téléchargé dans la limite impartie ; index CLIP, recherche texte→image et fusion pHash+CLIP restent non testés.
- Le seuil pHash est calibré sur 11 images synthétiques, sans garantie sur des captures réelles.
