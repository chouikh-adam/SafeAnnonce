# Fiche modèle — reranker_ft_v1

- Base : `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`
- Graine : 42 ; époques maximales : 2 ; lots : 8 ; lr : 2e-05 ; max_length : 256.
- Exemples : 280 train, 50 validation ; documents réservés exclus.
- Meilleure exactitude par paires en validation : **84.0%**.
- Durée : 2891 s ; limite 60 min non atteinte.
- Suivi : `mlflow` (backend fichier local activé explicitement, run `reranker_ft_v1`).
- Poids : `C:\Users\user\Desktop\RAG\models\reranker_ft_v1` (hors Git).

## Historique

| Époque | Perte | Exactitude validation | Secondes |
|---|---:|---:|---:|
| 1 | 0.7544 | 84.0% | 1518 |
| 2 | 0.4202 | 84.0% | 2891 |

## Limites

- L’exactitude par paires mesure uniquement le classement de la bonne section contre un négatif miné.
- Aucune mesure ici ne prouve une amélioration de la qualité des réponses : voir `eval/results_v2b.md`.
- Les 50 exemples de revue humaine doivent rester signalés comme non vérifiés tant qu’ils n’ont pas été relus.
