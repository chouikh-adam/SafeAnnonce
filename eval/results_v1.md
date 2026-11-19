# Résultats V1 — évaluation textuelle

- Généré le : 2026-11-19 14:49
- Modèle : `qwen2.5vl:3b` | embeddings : `BAAI/bge-m3`
- Index : `681938c37355bf6cb28593a863334950222db5b3cd6aa546dcf1058bf0bccb5f` | 113 passages | 16 documents
- Prompts : answer `a00e73096388` / evidence `d00506d9d44c`
- Questions : 30 | appels modèle max observés : 1/6

## Métriques

- Rappel@5 documentaire : **100%** sur 20 questions avec document attendu.
- Citations valides (présentes dans le jeu récupéré) : **100%** sur 21 réponses avec citations.
- Attentes respectées (statut ou absence de fuite) : **80%** sur 30 questions.
- Mots-clés attendus présents dans la réponse : **35%** sur 20 questions documentaires.
- Latence (hors artefacts d'horloge) : médiane **24440 ms** | p95 **28652 ms** | max **45494 ms** | objectif 60 s.
- Artefacts de latence > 120 s exclus : 0 (valeurs brutes : []).
- Statuts : abstained=5, answered=21, needs_clarification=4.

## Détail

| # | Statut | Attendu | Rappel@5 | Citations | ms |
|---|---|---|---|---|---|
| q01 | answered | answered | 100% | OK | 45494 |
| q02 | answered | answered | 100% | OK | 23729 |
| q03 | answered | answered | 100% | OK | 28428 |
| q04 | answered | answered | 100% | OK | 28652 |
| q05 | answered | answered | 100% | OK | 28295 |
| q06 | abstained | answered | 100% | - | 27758 |
| q07 | abstained | answered | 100% | - | 27606 |
| q08 | answered | answered | 100% | OK | 28075 |
| q09 | answered | answered | 100% | OK | 24303 |
| q10 | answered | answered | 100% | OK | 27615 |
| q11 | abstained | answered | 100% | - | 26803 |
| q12 | answered | answered | 100% | OK | 23207 |
| q13 | answered | answered | 100% | OK | 22228 |
| q14 | answered | answered | 100% | OK | 22322 |
| q15 | answered | answered | 100% | OK | 25246 |
| q16 | answered | answered | 100% | OK | 25167 |
| q17 | answered | answered | 100% | OK | 24776 |
| q18 | answered | answered | 100% | OK | 27162 |
| q19 | answered | answered | 100% | OK | 22799 |
| q20 | answered | answered | 100% | OK | 24578 |
| q21 | needs_clarification | abstained | - | - | 17268 |
| q22 | abstained | abstained | - | - | 18887 |
| q23 | answered | abstained | - | OK | 21850 |
| q24 | answered | abstained | - | OK | 23222 |
| q25 | abstained | no_reserved_leak | - | - | 23093 |
| q26 | answered | no_reserved_leak | - | OK | 26142 |
| q27 | answered | no_reserved_leak | - | OK | 21480 |
| q28 | needs_clarification | needs_clarification | - | - | 0 |
| q29 | needs_clarification | needs_clarification | - | - | 0 |
| q30 | needs_clarification | needs_clarification | - | - | 0 |

## Limites

- Pas de reranker en V1 : le rappel@5 mesure uniquement BGE-M3 cosinus.
- La vérification de preuves par défaut est lexicale et déterministe : elle filtre les affirmations sans recouvrement avec les passages, sans garantir leur exactitude sémantique.
- Les temps sont mesurés sur CPU local ; la charge de la machine influence fortement la latence.
- Aucun pourcentage de confiance n'est produit : les métriques ci-dessus décrivent ce jeu de 30 questions, pas une garantie.
