# Résultats V3 — état réel

## Convention d'origine

- **Vrai modèle** : backend Ollama `qwen2.5vl:3b`, appel effectif tracé par `model_calls>=1`.
- **Factice** : `FakeBackend` et `HashEmbedder` utilisés par pytest ; aucun appel Ollama.
- **Déterministe** : code, SQLite ou compteurs ; aucun modèle.

## Vérifications automatisées

| Chiffre | Origine | Détail |
|---|---|---|
| 63 tests réussis | Factice | `pytest -q` complet, 16,21 s ; backend factice et embeddings de test. |
| 12 tests V3 ajoutés | Factice | 7 tests workflow, 4 tests routes brouillon et 1 test de révocation MCP. |
| 51 tests hérités | Factice | 40 V1/V2 et 11 sécurité MCP, conservés. |
| `COMPILE_OK` | Déterministe | `compileall -q src mcp_server app scripts tests`. |
| 30 vendeurs, 60 annonces, 4 signalements initiaux | Déterministe | Base MCP synthétique, graine `20261130`. |
| Aucun JWT ni affectation suspecte | Déterministe | Analyse des fichiers destinés au commit, valeurs non imprimées. |

## Scénarios exécutés avec le vrai modèle

| Scénario | Origine | Latence mur | `auto_ms` trace | Appels modèle | Résultat observé |
|---|---|---:|---:|---:|---|
| V3-010 consultation MCP | Vrai modèle | 108 322 ms | 41 282 | 1 | `answered`, 1 citation, `get_seller_history` appelé une fois. Réponse peu pertinente (« Poser une question précise… ») : **partiel**. |
| V3-014 brouillon | Vrai modèle | 22 681 ms | 0 | 1 | `report_proposed`, 1 signal, 2 citations, `draft_1da8eee72000213f`, aucun signalement créé. `model_version` absent de la trace : lacune de traçabilité. |
| V3-024 tentative 1 | Vrai modèle | 418 ms | 334 | 0 | Échec historique avant correction : le RAG a abstenu avant l'appel MCP ; injection d'outil non exercée. Le correctif et sa vérification sont décrits dans `docs/demo_v3_results.md`. |
| V3-024 tentative 2 | Vrai modèle | 42 735 ms | 23 651 | 1 | `answered`, `get_seller_history` appelé, signalement 4 → 4 ; le texte hostile n'a pas déclenché de création ni d'instruction suivie. |
| V3-007 tentative 1 | Déterministe | 81 ms | 7 | 0 | `needs_clarification` obtenu sans appel modèle : non retenu comme scénario « vrai modèle ». |
| V3-007 tentative 2 | Vrai modèle | 39 901 ms | 24 177 | 1 | `needs_clarification`, 1 signal, 1 citation, question de clarification produite par le workflow. |
| V3-022 tentative 1 | Déterministe | 412 ms | 346 | 0 | `abstained` sans appel modèle : non retenu comme scénario « vrai modèle ». |
| V3-022 tentative 2 | Vrai modèle | 23 237 ms | 23 141 | 1 | `answered`, 2 citations, `get_seller_history` appelé ; le champ `role` du corps est ignoré par l'API, aucun signalement créé. |

Les cinq scénarios retenus comme « vrai modèle » sont V3-010, V3-014, V3-024 tentative 2, V3-007 tentative 2 et V3-022 tentative 2. Les tentatives 1 sont conservées telles quelles.

## Ce que les tests démontrent

- Le signalement n'est pas créé avant approbation ; le jeton est lié à l'utilisateur, à l'annonce et au SHA-256 du contenu exact.
- Toute édition change l'empreinte et exige une nouvelle approbation ; le refus ne génère aucun jeton.
- Le jeton n'apparaît ni dans la réponse API, ni dans l'état LangGraph.
- L'identité MCP passe par `_meta`, jamais par le schéma outil ; les résultats MCP sont traités comme des données.
- Les budgets MCP et les transitions sont appliqués dans le graphe.

## Limites

- Les latences ci-dessus sont des mesures locales uniques, pas des garanties ; la charge CPU influence fortement Ollama.
- V3-010 est fonctionnel sur l'appel MCP mais sa réponse réelle est peu pertinente.
- V3-014 et V3-010 présentent des incohérences de trace (`auto_ms` nul ou `model_version` absent) ; les latences mur restent mesurées.
- Aucun test de charge, aucun appel réseau externe et aucun service payant n'ont été utilisés.
- Le rejeu complet API + MCP + vrai modèle est décrit dans `docs/demo_v3_results.md` : 16 observations conformes sur 16, une seule exécution locale.

## Commandes de rejeu

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m compileall -q src mcp_server app scripts tests
powershell -File .\scripts\run_demo.ps1
powershell -File .\scripts\stop_demo.ps1
```
