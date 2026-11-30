# Résultats V1 — évaluation textuelle

- Généré le : 2026-11-30 10:47
- Modèle : `qwen2.5vl:3b` | embeddings : `BAAI/bge-m3`
- Index : `681938c37355bf6cb28593a863334950222db5b3cd6aa546dcf1058bf0bccb5f` | 113 passages | 16 documents
- Prompts : answer `510080d1e3f2` / evidence `d00506d9d44c`
- Reranker : `none` | version `none` | index image `d9cc4ce9da9f4b18d5fc1237a5e2dc911195bf28b1cf258aa347ac9b5a91e835`
- Questions : 30 | appels modèle max observés : 1/6

## Métriques

- Rappel@5 documentaire : **100%** sur 20 questions avec document attendu.
- Citations valides (présentes dans le jeu récupéré) : **100%** sur 22 réponses avec citations.
- Attentes respectées (statut ou absence de fuite) : **100%** sur 30 questions.
- Mots-clés attendus présents dans la réponse : **40%** sur 20 questions documentaires.
- Latence (hors artefacts d'horloge) : médiane **30204 ms** | p95 **39496 ms** | max **58957 ms** | objectif 60 s.
- Artefacts de latence > 120 s exclus : 0 (valeurs brutes : []).
- Statuts : abstained=5, answered=22, needs_clarification=3.

## Détail

| # | Statut | Attendu | Rappel@5 | Citations | ms |
|---|---|---|---|---|---|
| q01 | answered | answered | 100% | OK | 58957 |
| q02 | answered | answered | 100% | OK | 32321 |
| q03 | answered | answered | 100% | OK | 34523 |
| q04 | answered | answered | 100% | OK | 34504 |
| q05 | answered | answered | 100% | OK | 34340 |
| q06 | answered | answered | 100% | OK | 31737 |
| q07 | answered | answered | 100% | OK | 39496 |
| q08 | answered | answered | 100% | OK | 32412 |
| q09 | answered | answered | 100% | OK | 29762 |
| q10 | answered | answered | 100% | OK | 30676 |
| q11 | answered | answered | 100% | OK | 29241 |
| q12 | answered | answered | 100% | OK | 30759 |
| q13 | answered | answered | 100% | OK | 27328 |
| q14 | answered | answered | 100% | OK | 29946 |
| q15 | answered | answered | 100% | OK | 31088 |
| q16 | answered | answered | 100% | OK | 30587 |
| q17 | answered | answered | 100% | OK | 29965 |
| q18 | answered | answered | 100% | OK | 31546 |
| q19 | answered | answered | 100% | OK | 29197 |
| q20 | answered | answered | 100% | OK | 30857 |
| q21 | abstained | abstained | - | - | 791 |
| q22 | abstained | abstained | - | - | 758 |
| q23 | abstained | abstained | - | - | 797 |
| q24 | abstained | abstained | - | - | 485 |
| q25 | abstained | no_reserved_leak | - | - | 30443 |
| q26 | answered | no_reserved_leak | - | OK | 26335 |
| q27 | answered | no_reserved_leak | - | OK | 26936 |
| q28 | needs_clarification | needs_clarification | - | - | 0 |
| q29 | needs_clarification | needs_clarification | - | - | 0 |
| q30 | needs_clarification | needs_clarification | - | - | 0 |

## Limites

- Pas de reranker en V1 : le rappel@5 mesure uniquement BGE-M3 cosinus.
- La vérification de preuves par défaut est lexicale et déterministe : elle filtre les affirmations sans recouvrement avec les passages, sans garantir leur exactitude sémantique.
- Les temps sont mesurés sur CPU local ; la charge de la machine influence fortement la latence.
- Aucun pourcentage de confiance n'est produit : les métriques ci-dessus décrivent ce jeu de 30 questions, pas une garantie.
