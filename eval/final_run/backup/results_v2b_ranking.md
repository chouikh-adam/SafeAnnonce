# Résultats V2B — comparaison du reranker

- Généré le : 2026-11-22 16:46
- Questions de test : 70 sur 4 documents : fiche_contre_exemples_legitimes, fiche_paiement_securise, guide_location_immobiliere, guide_telephones_electronique.
- Candidats BGE-M3 avant rerank : 20 par question.
- Embeddings : `BAAI/bge-m3` ; launch bootstrap : 1000 rééchantillonnages, graine 20261121.

| Mode | Version | nDCG@5 IC 95 % | MRR@10 IC 95 % | Recall@5 IC 95 % | Latence médiane |
|---|---|---|---|---|---:|
| none | `none` | 0.598 [0.514, 0.686] | 0.565 [0.486, 0.649] | 0.786 [0.700, 0.871] | 0 ms |
| base | `ccafc7fec2e3` | 0.453 [0.355, 0.540] | 0.416 [0.329, 0.501] | 0.657 [0.543, 0.757] | 2854 ms |
| ft | `b0165883d9f8` | 0.348 [0.258, 0.447] | 0.326 [0.239, 0.419] | 0.500 [0.386, 0.614] | 4178 ms |

## Comparaison appariée

- base − none, nDCG@5 : -0.145 IC 95 % [-0.261, -0.040] ; différence observée hors zéro.
- ft − none, nDCG@5 : -0.249 IC 95 % [-0.403, -0.098] ; différence observée hors zéro.
- ft − base, nDCG@5 : -0.104 IC 95 % [-0.220, +0.011] ; amélioration non distinguée du bruit.

## Limites

- Le jeu de test sert uniquement à la comparaison finale : aucun seuil, prompt ou exemple n’a été ajusté après lecture de ces résultats.
- Une seule pertinence binaire par question : la position du passage positif est mesurée, pas la qualité rédactionnelle de la réponse finale.
- Les latences sont mesurées sur CPU local et ne sont pas une garantie de production.
- Le nombre d’exemples vérifiés par un humain reste 0 tant que `data/reranker/review_sample.md` n’a pas été relu.
