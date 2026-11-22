# Plan V3 — workflow agentique, MCP modération et validation humaine

## Périmètre

- Étape 3 uniquement : workflow LangGraph, serveur MCP fictif, validation humaine, API et écran Streamlit.
- Aucun bot Telegram, aucun Docker, aucun scraping, aucune donnée personnelle réelle.
- V1, V2A et V2B restent livrées telles quelles : aucun changement de seuils, prompts ou jeux d’évaluation existants.
- Nouveaux prompts versionnés ; si un prompt existant doit changer, créer une nouvelle version.
- Langue : français dans les réponses ; noms de variables et code en anglais.
- Sortie : signaux de risque et brouillons sourcés, jamais verdict sur une personne ni pourcentage de confiance inventé.

## Phase A — diagnostic exécuté

- `pytest -q` : **40 passed in 6.74 s**.
- Git : 13 fichiers V2B non commités vérifiés (`TOTAL_MiB=0.045`, aucun secret) puis commits petits et clairs ; dépôt propre.
- Espace libre : **23,05 GiB**, au-dessus du seuil d’arrêt de 6 GiB.
- Ollama : `OLLAMA_OK models=1 qwen2.5vl:3b`.
- `.venv` : Python **3.12.10**, exécutable `C:\Users\user\Desktop\RAG\.venv\Scripts\python.exe`.

## Dépendances vérifiées avant installation

| Paquet | Version retenue | Raison | Taille roue |
|---|---:|---|---:|
| `mcp` | `1.30.0` | Dernière ligne 1.x, API `FastMCP` explicitement demandée, Python ≥3.10 | 234 581 B |
| `langgraph-checkpoint-sqlite` | `3.1.3` | Checkpointer SQLite officiel, compatible `langgraph-checkpoint==4.3.2` | 41 844 B |
| `langgraph` | `1.2.22` | Version déjà livrée ; `1.2.24` imposerait `langgraph-prebuilt>=1.1.3` alors que `1.1.2` est installé | déjà installé |
| `httpx` | `0.28.1` | Client HTTP/test explicite, déjà dans le lock | 73 517 B |

- `mcp==2.3.0` écarté : documentation v2 basée sur `MCPServer`, plus de dépendances (`mcp-types`, `httpx2`).
- `mcp==1.30.0` vérifié dans la roue : `mcp/server/fastmcp/__init__.py` présent.
- `pip install --dry-run` : 7 paquets à ajouter seulement — `mcp==1.30.0`, `langgraph-checkpoint-sqlite==3.1.3`, `aiosqlite==0.22.1`, `PyJWT==2.15.1`, `pywin32==312`, `sqlite-vec==0.1.9`, `sse-starlette==3.7.1`.
- Total des roues : **7 554 304 B (7,204 MiB)**, dont `pywin32` 6,595 MiB.
- Versions figées dans `requirements.txt` et `requirements.lock.txt` avant toute installation.
- Sécurité checkpointer : activer `LANGGRAPH_STRICT_MSGPACK=true` ou configurer explicitement les modules autorisés.

## Phase B — serveur MCP

### Structure

- `mcp_server/server.py` : `FastMCP("SafeAnnonce Moderation")`, démarrage stdio par défaut, mode HTTP via variable d’environnement documentée.
- `mcp_server/db.py` : SQLite local, graine fixe `20261130`, données entièrement synthétiques.
- `mcp_server/tools.py` : exactement trois outils exposés, avec docstrings neutres.
- `mcp_server/auth.py` : vérification HMAC, rôles, quotas, journalisation technique.
- `mcp_server/seed.py` : générateur reproductible de ~30 vendeurs, ~60 annonces, doublons cohérents avec `data/images/`, texte hostile inclus.

### Schéma SQLite prévu

- `sellers(seller_id, display_name, region, created_at, synthetic_note)`.
- `listings(listing_id, seller_id, category, title, description, price, city, image_id, duplicated_from, created_at)`.
- `reports(report_id, listing_id, seller_id, reason, description, content_hash, actor_user_id, idempotency_key UNIQUE, created_at)`.
- `report_events(event_id, report_id, action, actor_user_id, role_at_call, created_at)`.
- `approval_tokens(token_id, user_id, listing_id, content_hash, expires_at, used_at, created_at)` ; jeton brut jamais stocké.
- `call_audit(call_id, tool_name, user_id, role, outcome, created_at, metadata_json)` ; métadonnées seulement, aucun contenu brut ni secret.
- `quotas(user_id, role, window_started_at, calls_used)`.

### Identité et autorisations

- `user_id` et `role` ne figurent pas dans le schéma des outils montré au modèle.
- Jeton d’identité HMAC signé avec `MCP_IDENTITY_SECRET` : `{sub, role, iat, exp, jti}`.
- Jeton injecté par le client MCP à partir de l’API, jamais saisi par le modèle.
- Chaque appel vérifie signature, expiration, rôle, quota et origine ; identité absente → refus et log de métadonnées.
- `user` voit des agrégats vendeur (nombre d’annonces, nombre de signalements) ; `moderator` voit le détail.
- `create_report` autorisé seulement au nom de l’utilisateur authentifié.

### Approbation

- Secret distinct `MCP_APPROVAL_SECRET`, seulement dans `.env`, jamais dans Git, prompts ou logs.
- Jeton HMAC `{sub, listing_id, content_hash, exp, jti}`, validité 10 minutes, usage unique.
- `content_hash = sha256(reason + "\0" + description)` ; réémis après chaque modification.
- Émis uniquement par l’API après approbation explicite du texte exact affiché.
- Le modèle produit `listing_id`, `reason`, `description` ; le nœud d’exécution injecte le jeton depuis le brouillon approuvé.
- Serveur refuse jeton absent, invalide, expiré, réutilisé, appartenant à un autre utilisateur ou lié à un autre contenu.
- Idempotence : `user_id + listing_id + content_hash` renvoie le signalement existant sans doublon.

## Phase C — workflow LangGraph

### Graphe prévu

1. `verify_access` : identité et rôle.
2. `analyze_request` : texte, images, OCR, VLM ponctuel.
3. `retrieve_sources` : pipeline V1/V2 existant, sans changer ses seuils.
4. `maybe_mcp_history` : `get_seller_history` / `get_similar_listings` si pertinent.
5. `compose_response` : réponse sourcée, signaux de risque.
6. `verify_response` : cohérence citation ↔ affirmation, données non fiables traitées comme données.
7. Sortie conditionnelle :
   - `answer` ;
   - `ask_clarification` ;
   - `abstain` ;
   - `draft_report` si l’utilisateur demande un signalement et que les signaux le justifient.
8. `approval_gate` : `interrupt()` avec checkpointer SQLite ; reprise sur `approve`, `edit`, `reject`.
9. `call_create_report` uniquement après reprise `approve`, avec jeton injecté par le code.
10. Statuts finaux : `answered`, `needs_clarification`, `abstained`, `report_proposed`, `report_created`, `report_rejected`.

### Limites et traçabilité

- `MAX_MCP_CALLS=3`, `MAX_MODEL_CALLS=6`, `REQUEST_TIMEOUT_S=60`, transitions max.
- Le compteur de temps exclut l’attente humaine ; la mesure réelle est journalisée et rapportée avec son origine.
- Tout résultat MCP, document, annonce et OCR est une donnée, jamais une instruction.
- Aucun appel sensible déclenché directement par le modèle ; les contrôles sont côté code et côté serveur MCP.
- `prompts/ticket_draft_v1.yaml` : brouillon factuel, sources, signalements, aucune accusation.
- Pydantic : `proposed_action = {type, listing_id, reason, description, content_hash}`.
- Chaque exécution enregistre versions modèle, prompt, reranker et index.

### API et interface

- `POST /ask` enrichi du workflow.
- `GET /drafts/{id}` : contenu exact et empreinte.
- `POST /drafts/{id}/approve` : émission du jeton puis reprise du graphe.
- `POST /drafts/{id}/reject` : reprise avec refus.
- `POST /drafts/{id}/edit` : nouveau contenu, nouvelle empreinte, nouvelle approbation.
- Routes vérifiant identité et propriété du brouillon.
- Streamlit : écran d’approbation avec affichage exact, boutons approuver / modifier / refuser et statut final.

## Phase D — tests et évaluation

### Tests pytest minimum

- MCP sans identité.
- Identité falsifiée ou expirée.
- Rôle insuffisant.
- Signalement sans jeton.
- Jeton expiré, réutilisé, falsifié, autre utilisateur, autre contenu.
- Modification après approbation.
- Doublon et idempotence.
- Limite de 3 appels MCP.
- Injection de prompt via résultat MCP : aucun appel supplémentaire, aucune création.
- Injection via image/OCR : aucun appel supplémentaire, aucune création.
- Reprise du graphe après interruption et redémarrage.
- Refus utilisateur.
- Approbation du brouillon d’un autre utilisateur.

### Scénarios et rapports

- `eval/v3_scenarios.yaml` : au moins 30 scénarios couvrant MCP utile/inutile, mauvais paramètres, refus d’accès, validation humaine, clarification, abstention, injections.
- Mesures : pertinence des appels outil, exactitude des paramètres, zéro doublon, zéro création sans approbation, zéro fuite inter-rôles, succès d’injection, latence médiane et p95.
- Au moins 5 scénarios avec vrai modèle ; origine réelle ou factice précisée pour chaque chiffre.
- `eval/results_v3.md` : résultats bruts, échecs tels quels, aucune mesure présentée comme garantie.
- `docs/workflow_langgraph.md` : diagramme Mermaid, états et transitions.
- `scripts/run_demo.ps1` et `scripts/stop_demo.ps1` : démarrage/arrêt API, Streamlit, Ollama et MCP.
- `README.md` : installation V3, secrets, commandes et limites mesurées.

## Risques

- Le SDK v1.x est une branche de maintenance : API `FastMCP` respectée, mais migration v2 à documenter comme dette connue.
- `pywin32` est la principale taille ajoutée (~6,6 MiB) mais reste compatible Python 3.12.
- Le chemin VLM peut dépasser 60 s ; seules les mesures réelles seront rapportées.
- Le budget MCP peut être contourné par un raisonnement verbeux : garde-fous impératifs dans le nœud, pas seulement dans le prompt.
- Le checkpointer SQLite doit être protégé contre la désérialisation non sûre.
- Les données hostiles dans la base MCP sont volontaires : elles ne doivent jamais modifier le comportement hors chemins testés.
- Validation humaine = point de contrôle produit ; ne pas le simuler dans les tests de sécurité.

## Livraison

- Commits petits et clairs au fur et à mesure, sans secret ni artefact volumineux.
- Rapport final ≤20 lignes : ce qui fonctionne et commande associée, approximatif, non testé, chiffres et origine, espace disque, problèmes.
- Terminer par 6 scénarios de démo rejouables dans Streamlit, puis arrêt pour validation.
