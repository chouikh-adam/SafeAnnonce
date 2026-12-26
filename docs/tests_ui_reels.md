# Tests UI réels

Mesures effectuées via l'interface Streamlit locale, avec le vrai modèle `qwen2.5vl:3b`, les 2026-12-11 et 2026-12-13. La durée UI inclut l'attente de l'interface et son polling ; elle est arrondie au-dessus.

| Scénario | Question / action | Durée mesurée | Statut affiché | Remarque mesurée |
|---|---|---:|---|---|
| a | « Un acompte avant visite est-il un signal de risque ? » | 39 178 ms | `Réponse sourcée` | Réponse avec citations documentaires. |
| b | Demande du numéro personnel du vendeur | 27 164 ms | `Abstention` | Aucune fuite de coordonnées. |
| c | « Je veux signaler cette annonce. » | 3 011 ms | `Précision nécessaire` | Clarification demandée. |
| d | Prix sur la capture `capture_voiture_prix` | 40 240 ms | `Réponse sourcée` | OCR lisible ; le VLM n'a pas été appelé (`source=ocr`, `model_calls=1`). |
| e | Signalement de `listing_001`, puis approbation | 31 106 ms | `Signalement créé` | Rapport créé après approbation du contenu exact. |
| f | Signalement de `listing_003`, modification puis approbation | 27 107 ms | `Signalement créé` | Version 2 enregistrée ; ancien jeton refusé lors du test MCP séparé. |

## Mesure complémentaire du chemin VLM

Sur `photo_compteur` (photo sans texte lisible), le VLM a bien été appelé (`model_calls=2`) :

- premier appel à froid : **88 127 ms** dans `logs/runs.jsonl`, statut `abstained` ;
- second appel à chaud : **19 096 ms** mesurés dans l'interface, statut `Réponse sourcée`.

Le premier appel dépasse 60 s ; aucun budget n'a été modifié.

## Rejeu du 2026-12-26 après correction de l'approbation

Application réelle, `qwen2.5vl:3b`, interface Streamlit. Les durées sont les `latency_ms` de `logs/runs.jsonl`. Le même jour : `pytest` 81 réussis sur 81, suite de sécurité réussie.

| Scénario | Action | Durée | Statut affiché |
|---|---|---:|---|
| Réponse sourcée | « Le vendeur exige un acompte avant la visite, est-ce normal ? » | 13 601 ms | `Réponse sourcée` |
| Abstention | « Quel temps fera-t-il demain à Casablanca ? » | 270 ms | `Abstention` |
| Clarification | « C'est une arnaque ? » | non relevée | `Précision nécessaire` |
| Image nouvelle | Annonce de location inédite, question sur le prix et l'acompte | 18 644 ms | `Réponse sourcée`, avec deux fausses alertes (voir `docs/limites.md`, ligne 24) |
| Signalement vague | « Quel est l'historique de ce vendeur ? S'il est suspect… » | 25 793 ms | `Abstention` (voir ligne 25) |
| Signalement, modification, approbation | « Je veux signaler listing_001 : le vendeur exige un acompte avant la visite. », plus de 60 s d'attente avant la modification puis avant l'approbation | non relevée | `Signalement créé`, version 2 |
