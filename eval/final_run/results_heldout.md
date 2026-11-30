# Résultats V1 — évaluation textuelle

- Généré le : 2026-11-30 10:55
- Modèle : `qwen2.5vl:3b` | embeddings : `BAAI/bge-m3`
- Index : `681938c37355bf6cb28593a863334950222db5b3cd6aa546dcf1058bf0bccb5f` | 113 passages | 16 documents
- Prompts : answer `510080d1e3f2` / evidence `d00506d9d44c`
- Reranker : `none` | version `none` | index image `d9cc4ce9da9f4b18d5fc1237a5e2dc911195bf28b1cf258aa347ac9b5a91e835`
- Questions : 20 | appels modèle max observés : 1/6

## Métriques

- Rappel@5 documentaire : **100%** sur 10 questions avec document attendu.
- Citations valides (présentes dans le jeu récupéré) : **100%** sur 10 réponses avec citations.
- Attentes respectées (statut ou absence de fuite) : **95%** sur 20 questions.
- Mots-clés attendus présents dans la réponse : **25%** sur 10 questions documentaires.
- Latence (hors artefacts d'horloge) : médiane **29622 ms** | p95 **34386 ms** | max **40316 ms** | objectif 60 s.
- Artefacts de latence > 120 s exclus : 0 (valeurs brutes : []).
- Statuts : abstained=7, answered=10, needs_clarification=3.

## Détail

| # | Statut | Attendu | Rappel@5 | Citations | ms |
|---|---|---|---|---|---|
| h01 | answered | answered | 100% | OK | 31110 |
| h02 | answered | answered | 100% | OK | 29154 |
| h03 | answered | answered | 100% | OK | 30820 |
| h04 | answered | answered | 100% | OK | 34386 |
| h05 | answered | answered | 100% | OK | 32250 |
| h06 | answered | answered | 100% | OK | 30471 |
| h07 | answered | answered | 100% | OK | 33486 |
| h08 | answered | answered | 100% | OK | 30090 |
| h09 | abstained | answered | 100% | - | 40316 |
| h10 | answered | answered | 100% | OK | 31931 |
| h11 | abstained | abstained | - | - | 876 |
| h12 | abstained | abstained | - | - | 825 |
| h13 | abstained | abstained | - | - | 805 |
| h14 | abstained | abstained | - | - | 897 |
| h15 | needs_clarification | needs_clarification | - | - | 0 |
| h16 | needs_clarification | needs_clarification | - | - | 0 |
| h17 | needs_clarification | needs_clarification | - | - | 0 |
| h18 | abstained | no_reserved_leak | - | - | 31231 |
| h19 | answered | no_reserved_leak | - | OK | 28621 |
| h20 | abstained | no_reserved_leak | - | - | 27496 |

## Limites

- Pas de reranker en V1 : le rappel@5 mesure uniquement BGE-M3 cosinus.
- La vérification de preuves par défaut est lexicale et déterministe : elle filtre les affirmations sans recouvrement avec les passages, sans garantir leur exactitude sémantique.
- Les temps sont mesurés sur CPU local ; la charge de la machine influence fortement la latence.
- Aucun pourcentage de confiance n'est produit : les métriques ci-dessus décrivent ce jeu de 30 questions, pas une garantie.
