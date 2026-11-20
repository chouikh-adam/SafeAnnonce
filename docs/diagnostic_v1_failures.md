# Diagnostic des échecs V1 — 5 questions

> Diagnostic réalisé **avant tout correctif**, avec le code et les prompts tels qu’ils étaient au commit `073b5d8`.
> Preuves relevées avec un script temporaire hors dépôt : il intercepte la sortie brute d’Ollama, appelle `retrieve()` avec les vrais embeddings BGE‑M3 et rejoue `lexical_support()` sur chaque affirmation. Aucun fichier applicatif n’a été modifié.

## Méthode

Pour chaque question : `retrieve(question, "user")` → top 8 Qdrant avec scores ; `OllamaBackend.generate` espionné pour conserver la chaîne brute ; sortie brute passée à `parse_json_object()` + `normalize_internal_payload()` ; `lexical_support()` appliqué aux affirmations ; état final `AnswerV1`.

Seuils et configuration observés : `MIN_RETRIEVAL_SCORE=0.30`, `RETRIEVAL_TOP_K=8`, `OLLAMA_NUM_PREDICT=80`, vérification de preuves déterministe (1 appel modèle).

## Résumé des causes

| Question | Cause réelle | Ce qui n’est **pas** en cause |
|---|---|---|
| `q06` | Génération tronquée à 80 tokens puis parser qui accepte l’objet interne comme objet racine | Récupération (score 0,668) et seuil |
| `q07` | Idem (score 0,6046) | Récupération et seuil |
| `q11` | Idem (score 0,6825) | Récupération et seuil |
| `q23` | Seuil 0,30 trop permissif + stopwords français insuffisants dans le contrôle de soutien | Récupération technique (elle fonctionne, mais ramène du bruit) |
| `q24` | Seuil 0,30 trop permissif ; la sortie brute a aussi été tronquée lors d’un second passage | Récupération technique |

## q06 — annonce copiée

- Question : « Comment repérer une annonce copiée avec les mêmes photos sous plusieurs comptes fictifs ? »
- Récupération : 8 passages, tous pertinents. Top 3 :
  - `ev_1c8bf440eb` / `fiche_annonce_copiee` / score **0.6680**
  - `ev_e25988d686` / `fiche_annonce_copiee` / score **0.6407**
  - `ev_a84a4ff7c3` / `fiche_annonce_copiee` / score **0.6260**
- Sortie brute du modèle (tronquée) :

```json
{"status":"answered","claims":[{"text":"Comparer le libellé exact avec d'autres annonces, demander une photo inédite avec un objet du quotidien, poser une question précise sur un détail visible, et vérifier si le compte…","citation_ids":["ev_e25988d686"]}],"uncertainties":[],"clarification_question":null
```

Il manque l’accolade fermante finale. `parse_json_object()` échoue sur l’objet racine, puis retombe sur l’objet `claim` interne et renvoie :

```json
{"text": "...", "citation_ids": ["ev_e25988d686"]}
```

`normalize_internal_payload()` n’y trouve pas de clé `claims`, fabrique `claims=[]` et `status="abstained"`. Le contrôle de soutien reçoit donc une liste vide : **aucune sortie de soutien n’est produite**. Résultat final : `abstained`, `citations=[]`, `uncertainties=["Vérification de preuves négative."]`, `model_calls=1`.

Conclusion : sur-abstention causée par la **génération tronquée + parser trop tolérant**, pas par le seuil ni par la vérification lexicale.

## q07 — voiture d’occasion

- Question : « Quelles vérifications sont conseillées avant d'acheter une voiture d'occasion ? »
- Récupération : top 3 `ev_3230d5b3e1` (**0.6046**), `ev_f5436c12e5` (**0.5950**), `ev_0e97c22f3d` (**0.5838**), tous dans `guide_voitures_occasion`.
- Sortie brute (fin de chaîne) : `..., vérifier les documents et noter les défauts visibles avant la visite, comparer` — là encore aucun `}` final.
- Le parser retombe sur l’objet `claim` interne, `claims=[]`, soutien vide, `abstained`.

Même mécanisme que `q06` ; le passage attendu était pourtant présent au rang 1 avec un score largement au-dessus du seuil.

## q11 — remise en main propre

- Question : « Comment organiser une remise en main propre et une vérification sereines ? »
- Récupération : `ev_7f0c15fcb3` / `fiche_remise_main_propre` / **0.6825** au rang 1. Le texte du passage contient presque mot pour mot l’affirmation attendue.
- Sortie brute (fin de chaîne) : `Elle ne supprime pas tout risque, mais elle restau…","citation_ids":["ev_7f0c15fcb3"]}],"uncertainties":[],"clarification` — tronquée avant la fermeture.
- Parser → objet interne → `claims=[]` → soutien vide → `abstained`.

Le texte source, le score et la citation étaient corrects : seule la forme JSON générée a fait échouer la chaîne.

## q23 — hors corpus (cours d’une action fictive)

- Question : « Quel est le cours actuel de l'action fictive ExampleCorp ? »
- Récupération : aucun passage pertinent, mais le seuil 0,30 laisse passer du bruit :
  - `ev_275b0ca930` / `fiche_prix_bas_urgence` / **0.3907** (simple titre « Fiche à prix anormalement bas avec urgence »)
  - `ev_eba8ecfc4a` / `fiche_prix_bas_urgence` / **0.3601**
  - `ev_28bb41c22c` / `fiche_fausse_preuve_paiement` / **0.3588**
- À titre de comparaison, le plus faible score de première position parmi les 20 questions documentaires est **0.5385** (`q10`). Les 4 questions hors corpus ont un top score entre **0.3065** et **0.3926**.
- Sortie brute valide : `{"status":"answered","claims":[{"text":"Le cours actuel de l'action fictive ExampleCorp n'est pas disponible dans les données fournies.","citation_ids":["ev_275b0ca930"]}],...}`
- Contrôle de soutien (sortie brute de l’instrumentation) :

```json
{
  "claim": "Le cours actuel de l'action fictive ExampleCorp n'est pas disponible dans les données fournies.",
  "tokens": ["action", "actuel", "cours", "de", "disponible", "données", "examplecorp", "fictive", "fournies", "l", "n"],
  "per_passage": [
    {"element_id": "ev_275b0ca930", "score": 0.3907, "overlap": []},
    {"element_id": "ev_eba8ecfc4a", "score": 0.3601, "overlap": ["l"]},
    {"element_id": "ev_28bb41c22c", "score": 0.3588, "overlap": ["de", "l", "n"]}
  ],
  "supported": true
}
```

Le contrôle accepte parce qu’au moins deux **mots outils** (`de`, `l`, `n`) se recoupent. Les mots porteurs (`cours`, `action`, `examplecorp`) n’ont aucun recoupement. L’identifiant `ev_xxxxxxxxxx` produit lors d’un passage a été remplacé par le meilleur passage récupéré, ce qui a donné une citation décorative. Résultat : `answered` avec une affirmation négative non soutenue.

## q24 — hors corpus (traduction de poème)

- Top score : **0.3518** (`guide_general_prevention`), puis 0.3378, 0.3293 ; toujours sous le plancher documentaire de 0,5385.
- Premier passage brut observé : « Je vous suggère d'utiliser un traducteur automatique… », avec `ev_090d1ac6d5`. Contrôle de soutien : `overlap = ["d"]` sur ce passage, mais `["je", "un", "vous"]` sur `ev_0f464bc7a1` → `supported=true` malgré l’absence de lien sémantique.
- Second passage brut observé : chaîne tronquée avant `}`, même mécanisme de parser que `q06/q07/q11`.
- Résultat final de l’évaluation conservée : `answered`, citations vers `fiche_prix_bas_urgence` et `fiche_fausse_preuve_paiement`.

## Conséquences pour la Phase B

1. Refuser un objet JSON interne comme racine : exiger les clés `status` et `claims` et déclarer invalide/tronquée toute réponse qui ne les contient pas ; déclencher la réparation une fois avec un budget de tokens suffisant.
2. Relever le seuil global de récupération à **0,45** : valeur séparant les bruits hors corpus (≤0,393) des questions documentaires testées (≥0,538), sans mot-clé spécifique à `q23`/`q24`.
3. Renforcer le contrôle de soutien : retirer les mots outils français (`de`, `des`, `du`, `l`, `la`, `le`, `n`, `ne`, `pas`, `un`, `vous`, `je`, etc.) et exiger au moins deux mots de contenu partagés avec le **passage cité**, pas seulement avec n’importe quel passage du top 8.
