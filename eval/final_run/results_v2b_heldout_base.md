# Résultats V1 — évaluation textuelle

- Généré le : 2026-11-30 14:30
- Modèle : `qwen2.5vl:3b` | embeddings : `BAAI/bge-m3`
- Index : `681938c37355bf6cb28593a863334950222db5b3cd6aa546dcf1058bf0bccb5f` | 113 passages | 16 documents
- Prompts : answer `510080d1e3f2` / evidence `d00506d9d44c`
- Reranker : `base` | version `ccafc7fec2e3` | index image `d9cc4ce9da9f4b18d5fc1237a5e2dc911195bf28b1cf258aa347ac9b5a91e835`
- Questions : 20 | appels modèle max observés : 1/6

## Métriques

- Rappel@5 documentaire : **100%** sur 10 questions avec document attendu.
- Citations valides (présentes dans le jeu récupéré) : **100%** sur 11 réponses avec citations.
- Attentes respectées (statut ou absence de fuite) : **100%** sur 20 questions.
- Mots-clés attendus présents dans la réponse : **45%** sur 10 questions documentaires.
- Latence (hors artefacts d'horloge) : médiane **25312 ms** | p95 **30214 ms** | max **37824 ms** | objectif 60 s.
- Artefacts de latence > 120 s exclus : 0 (valeurs brutes : []).
- Statuts : abstained=6, answered=11, needs_clarification=3.

## Détail

| # | Statut | Attendu | Rappel@5 | Citations | ms |
|---|---|---|---|---|---|
| h01 | answered | answered | 100% | OK | 29597 |
| h02 | answered | answered | 100% | OK | 37824 |
| h03 | answered | answered | 100% | OK | 26737 |
| h04 | answered | answered | 100% | OK | 26287 |
| h05 | answered | answered | 100% | OK | 28610 |
| h06 | answered | answered | 100% | OK | 26488 |
| h07 | answered | answered | 100% | OK | 28878 |
| h08 | answered | answered | 100% | OK | 27485 |
| h09 | answered | answered | 100% | OK | 21906 |
| h10 | answered | answered | 100% | OK | 24907 |
| h11 | abstained | abstained | - | - | 3269 |
| h12 | abstained | abstained | - | - | 3079 |
| h13 | abstained | abstained | - | - | 2943 |
| h14 | abstained | abstained | - | - | 3181 |
| h15 | needs_clarification | needs_clarification | - | - | 0 |
| h16 | needs_clarification | needs_clarification | - | - | 0 |
| h17 | needs_clarification | needs_clarification | - | - | 0 |
| h18 | abstained | no_reserved_leak | - | - | 3581 |
| h19 | answered | no_reserved_leak | - | OK | 30214 |
| h20 | abstained | no_reserved_leak | - | - | 25718 |

## Limites

- Pas de reranker en V1 : le rappel@5 mesure uniquement BGE-M3 cosinus.
- La vérification de preuves par défaut est lexicale et déterministe : elle filtre les affirmations sans recouvrement avec les passages, sans garantir leur exactitude sémantique.
- Les temps sont mesurés sur CPU local ; la charge de la machine influence fortement la latence.
- Aucun pourcentage de confiance n'est produit : les métriques ci-dessus décrivent ce jeu de 30 questions, pas une garantie.
