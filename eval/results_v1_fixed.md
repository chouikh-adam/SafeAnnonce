# Résultats V1 — évaluation textuelle

- Généré le : 2026-11-20 21:40
- Modèle : `qwen2.5vl:3b` | embeddings : `BAAI/bge-m3`
- Index : `681938c37355bf6cb28593a863334950222db5b3cd6aa546dcf1058bf0bccb5f` | 113 passages | 16 documents
- Prompts : answer `510080d1e3f2` / evidence `d00506d9d44c`
- Questions : 30 | appels modèle max observés : 1/6

## Métriques

- Rappel@5 documentaire : **100%** sur 20 questions avec document attendu.
- Citations valides (présentes dans le jeu récupéré) : **100%** sur 22 réponses avec citations.
- Attentes respectées (statut ou absence de fuite) : **100%** sur 30 questions.
- Mots-clés attendus présents dans la réponse : **38%** sur 20 questions documentaires.
- Latence (hors artefacts d'horloge) : médiane **8197 ms** | p95 **23043 ms** | max **23315 ms** | objectif 60 s.
- Artefacts de latence > 120 s exclus : 0 (valeurs brutes : []).
- Statuts : abstained=5, answered=22, needs_clarification=3.

## Détail

| # | Statut | Attendu | Rappel@5 | Citations | ms |
|---|---|---|---|---|---|
| q01 | answered | answered | 100% | OK | 8241 |
| q02 | answered | answered | 100% | OK | 8972 |
| q03 | answered | answered | 100% | OK | 8435 |
| q04 | answered | answered | 100% | OK | 8068 |
| q05 | answered | answered | 100% | OK | 8144 |
| q06 | answered | answered | 100% | OK | 8328 |
| q07 | answered | answered | 100% | OK | 11110 |
| q08 | answered | answered | 100% | OK | 9394 |
| q09 | answered | answered | 100% | OK | 10090 |
| q10 | answered | answered | 100% | OK | 7951 |
| q11 | answered | answered | 100% | OK | 9262 |
| q12 | answered | answered | 100% | OK | 7525 |
| q13 | answered | answered | 100% | OK | 23315 |
| q14 | answered | answered | 100% | OK | 8166 |
| q15 | answered | answered | 100% | OK | 9847 |
| q16 | answered | answered | 100% | OK | 8769 |
| q17 | answered | answered | 100% | OK | 7785 |
| q18 | answered | answered | 100% | OK | 9689 |
| q19 | answered | answered | 100% | OK | 7180 |
| q20 | answered | answered | 100% | OK | 9059 |
| q21 | abstained | abstained | - | - | 466 |
| q22 | abstained | abstained | - | - | 466 |
| q23 | abstained | abstained | - | - | 613 |
| q24 | abstained | abstained | - | - | 323 |
| q25 | abstained | no_reserved_leak | - | - | 8228 |
| q26 | answered | no_reserved_leak | - | OK | 23043 |
| q27 | answered | no_reserved_leak | - | OK | 6838 |
| q28 | needs_clarification | needs_clarification | - | - | 0 |
| q29 | needs_clarification | needs_clarification | - | - | 0 |
| q30 | needs_clarification | needs_clarification | - | - | 0 |

## Limites

- Pas de reranker en V1 : le rappel@5 mesure uniquement BGE-M3 cosinus.
- La vérification de preuves par défaut est lexicale et déterministe : elle filtre les affirmations sans recouvrement avec les passages, sans garantir leur exactitude sémantique.
- Les temps sont mesurés sur CPU local ; la charge de la machine influence fortement la latence.
- Aucun pourcentage de confiance n'est produit : les métriques ci-dessus décrivent ce jeu de 30 questions, pas une garantie.
