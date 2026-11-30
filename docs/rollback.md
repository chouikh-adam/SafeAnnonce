# Retour arrière — BLOC B

État de référence avant BLOC B : tag `v3`, puis deux commits BLOC A (`1877bf3 deps: fix clean install with PyTorch CPU index`, `1f2a25c docs: record validated clean installation`). Le tag `v4-partiel` marque la livraison BLOC B une fois les commits créés.

Les fichiers suivants ont été restaurés automatiquement après les rejeux et ne doivent pas contenir de différence de contenu liée à l'évaluation : `docs/vlm_latency.md`, `eval/results_v2b_ranking.md`, `docs/image_similarity.md`. Les rapports V2B historiques `eval/results_v2b_heldout_*.md` n'ont pas été écrasés : les nouveaux rejeux sont dans `eval/final_run/`.

## Retirer le BLOC B sans détruire l'historique

```powershell
git log --oneline v3..HEAD
git revert --no-edit <sha_du_commit_bloc_b>
```

Répéter `git revert` pour chaque commit BLOC B, du plus récent au plus ancien. Si le tag `v4-partiel` a été créé :

```powershell
git tag -d v4-partiel
```

## Revenir au dernier état connu sans cherry-pick

```powershell
git diff --stat v3..HEAD
git restore --source=v3 -- README.md
git clean -nd
```

`git clean -nd` montre les fichiers non suivis qui seraient supprimés ; ne pas ajouter `-f` sans vérification explicite.

## Données locales

- La base MCP est recréée par `python scripts\seed_mcp_db.py --force` ; elle contient uniquement des données synthétiques.
- Les brouillons et rapports générés pendant la démo sont locaux et fictifs ; aucun signalement réel n'est envoyé.
- Les backups utilisés par l'orchestrateur sont dans `eval/final_run/backup/` pendant une exécution ; les fichiers originaux sont restaurés même en cas d'erreur.

## Procédure à éviter

`git reset --hard v3` supprime le travail local non commité. Ne l'utiliser que sur décision explicite et après `git status --short`.
