# Résultats V3 — état réel

## Vérifications exécutées

- `pytest -q` : **61 tests réussis** en 10,65 s.
- `compileall -q src mcp_server app scripts tests` : **COMPILE_OK**.
- Tests ajoutés : 6 tests du workflow LangGraph et 4 tests des routes de brouillon.
- Tests existants : 40 tests V1/V2, 11 tests de sécurité MCP, tous conservés.
- Dépendances figées vérifiées avec `pip check` : aucune dépendance cassée.
- Base MCP synthétique : 30 vendeurs et 60 annonces générés avec la graine `20261130`.

##Ce qui est démontré par les tests

- Le signalement n'est pas créé avant approbation.
- Le jeton d'approbation est lié à l'utilisateur, à l'annonce et au SHA-256 du contenu exact.
- Toute édition change l'empreinte et exige une nouvelle approbation.
- Le refus ne génère aucun jeton et ne crée aucun signalement.
- Le jeton n'apparaît ni dans la réponse API, ni dans l'état LangGraph.
- Les outils MCP exposent uniquement leurs paramètres métier ; l'identité passe par `_meta`.
- Les résultats MCP contenant des instructions sont traités comme des données.
- Les budgets MCP et les transitions sont appliqués dans le graphe.
- L'utilisateur ne peut pas modifier son rôle via le corps de requête.

##Limites

- Les 6 scénarios marqués `run_with_model: true` dans `eval/v3_scenarios.yaml` ne sont pas encore exécutés avec Ollama.
- Aucun temps de réponse réel n'est mesuré ici ; `10,08 s` est la durée de la suite pytest, pas une latence utilisateur.
- Aucun test de charge, aucun test réseau externe et aucun appel à un service payant n'ont été effectués.
- Le client Streamlit, les scripts de démonstration et le flow complet API + MCP + Ollama restent à valider manuellement.
- Les chiffres ci-dessus décrivent l'état du dépôt au moment de l'exécution ; ils ne garantissent pas un comportement en production.

##Commandes de rejeu

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m compileall -q src mcp_server app scripts tests
powershell -File .\scripts\run_demo.ps1
powershell -File .\scripts\stop_demo.ps1
```
