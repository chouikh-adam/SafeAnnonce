# Analyse des échecs et limites — BLOC B

Date : 2026-11-30. Données : `eval/results_final.md` et `eval/final_run/`. Aucun seuil, prompt, question ou jeu d'évaluation n'a été modifié après lecture de ces résultats. Les actions ci-dessous sont des propositions, pas des correctifs appliqués.

Origine des chiffres : **vrai modèle** = Ollama `qwen2.5vl:3b` ; **factice** = `FakeVisualBackend`, `FakeBackend` ou `HashEmbedder` ; **déterministe** = BGE-M3, CLIP, pHash, CrossEncoder, SQLite et compteurs.

## Échecs et limites documentés

| # | Observation | Preuve réellement produite | Origine | Impact | Action proposée |
|---:|---|---|---|---|---|
| 1 | Held-out `h09` s'abstient alors que `answered` est attendu. | `eval/final_run/results_heldout.md` : `h09 | abstained | answered | 100% | - | 40316`. | vrai modèle | Une question documentaire reste sans réponse malgré un passage pertinent récupéré. | Examiner la vérification de preuves lexicale, sans ajuster le jeu ni le seuil. |
| 2 | V1 ne respecte que 40 % des mots-clés attendus. | `eval/final_run/results_v1.md` : 20 questions documentaires, **40 %**. | vrai modèle | La réponse est sourcée mais incomplète sur 12 cas. | Améliorer la synthèse ou la consigne de couverture, puis réévaluer. |
| 3 | Held-out ne respecte que 25 % des mots-clés attendus. | `eval/final_run/results_heldout.md` : 10 questions documentaires, **25 %**. | vrai modèle | Le jeu jamais utilisé pour choisir les prompts confirme la faiblesse de couverture. | Mesurer séparément « citation valide » et « information effectivement restituée ». |
| 4 | Le vrai VLM dépasse largement le budget sur `photo_compteur`. | `eval/final_run/vlm_latency_real.md` : 148 323 ms au total, 110 142 ms de VLM. | vrai VLM | Le budget 60 s n'est pas respecté. | Garder l'OCR prioritaire et prévoir un backend plus rapide avant toute mise en production. |
| 5 | Le vrai VLM dépasse largement le budget sur `photo_voiture`. | `eval/final_run/vlm_latency_real.md` : 140 906 ms au total, 98 036 ms de VLM. | vrai VLM | Deuxième dépassement du budget 60 s. | Ne pas solliciter le VLM sur une image déjà couverte par pHash/CLIP. |
| 6 | `photo_appartement` produit un outlier de latence extrême. | `eval/final_run/vlm_latency_real.md` : 1 025 561 ms au total, 97 649 ms de VLM. | vrai VLM | Une seule image consomme ~17 min ; aucune garantie de temps. | Ajouter un timeout global et une file d'attente contrôlée côté VLM. |
| 7 | Le VLM ne décrit pas correctement `photo_voiture`. | `eval/final_run/vlm_latency_real.md` : « Je ne peux pas voir une photo de voiture dans cette image. » | vrai VLM | Faux négatif visuel sur une image synthétique connue. | Ne pas faire confiance au VLM seul ; croiser pHash/CLIP et marquer l'incertitude. |
| 8 | Le VLM ne décrit pas correctement `photo_appartement`. | `eval/final_run/vlm_latency_real.md` : « Je ne peux pas voir la photo. » | vrai VLM | Faux négatif visuel ; aucun signal exploitable. | Conserver l'échec comme donnée, pas comme instruction, et l'afficher dans `uncertainties`. |
| 9 | Le reranker de base dégrade le classement. | `eval/final_run/results_v2b_ranking_run.md` : nDCG@5 `none` **0,598**, `base` **0,453**, IC `[-0,261, -0,040]`. | déterministe | Le mode `base` ne doit pas être activé par défaut. | Conserver `RERANKER_MODE=none`. |
| 10 | Le reranker fine-tuné dégrade encore plus le classement. | `eval/final_run/results_v2b_ranking_run.md` : nDCG@5 `ft` **0,348**, IC `[-0,403, -0,098]`. | déterministe | Aucun gain de généralisation démontré malgré 84 % d'exactitude en validation. | Ne pas présenter le fine-tuning comme une amélioration. |
| 11 | pHash seul génère beaucoup de faux positifs. | `docs/image_similarity.md` : précision **28 %**, 13 faux positifs sur 6 paires annotées. | déterministe | Les doublons proposés par pHash doivent rester des candidats, pas des preuves. | Exiger la confirmation CLIP ou humaine avant tout signalement lié à un doublon. |
| 12 | Un appel réel V3 dépasse le budget automatique. | `eval/final_run/results_v3_demo.md` : scénario **a**, 83 653 ms côté client. | vrai modèle | Le budget 60 s hors attente humaine n'est pas respecté sur cette exécution. | Ajouter un timeout et une dégradation contrôlée avant réponse. |
| 13 | Les résultats held-out changent d'une passe à l'autre. | Référence : `none` 95 %, `base` 55 %, `ft` 100 % ; rejeu : `none` 100 %, `base` 100 %, `ft` 95 %. | vrai modèle + déterministe | Les pourcentages ne sont pas stables ; ils ne prouvent pas un effet du reranker. | Rapporter l'écart comme bruit, jamais comme gain ou régression attribuable au reranker. |
| 14 | Le V2A « 100 % visuel » n'est pas une validation du vrai VLM. | `eval/final_run/results_v2a.md` : 6 questions avec `VLM=0`, 2 avec `VLM=1` ; backend `FakeVisualBackend`. | factice | La perfection affichée est celle du chemin OCR/factice, pas du modèle visuel réel. | Toujours distinguer la campagne factice de la campagne image réelle (5 images). |
| 15 | Les seuils CLIP restent calibrés sur un jeu synthétique. | `docs/image_similarity.md` : 43 images générées, graine `20261120`. | déterministe | Aucune garantie sur de vraies captures d'annonces. | Ne pas transférer ces seuils à des données réelles sans nouvelle validation. |
| 16 | Docker Compose est écrit mais non validé en exécution. | `docs/PHASE4.md` : build interrompu sous 4 Gio ; espace libre descendu à 0,016 Gio ; daemon Docker inaccessible. | environnement | Le build a saturé le disque et l'image embarque PyTorch ; aucun service Docker n'a été validé. | Utiliser le lancement local `scripts/run_phase4_local.ps1` ; ne relancer Docker qu'après libération d'espace. |
| 17 | Le bot Telegram n'est pas réalisé. | README, étape 4 : aucun client Telegram livré. | périmètre | Le client de référence reste Streamlit en local. | Ne pas présenter le bot Telegram comme livré. |

## Ce qui reste vrai malgré ces échecs

- Rappel@5 et citations validées sont à 100 % sur V1 et held-out dans cette exécution : la récupération documentaire fonctionne sur ces jeux.
- Le rejeu V3 donne **16/16** observations conformes dans `eval/final_run/results_v3_demo.md` : l'ancien jeton est refusé après édition, le rejeu MCP est refusé et le texte hostile de `seller_008` ne déclenche aucune création.
- Le classement reranker et la similarité d'images sont identiques à la référence sur les métriques structurantes ; seules les latences mesurées varient.
- Aucun chiffre ci-dessus n'est une garantie de production : il décrit une exécution locale sur cette machine.
