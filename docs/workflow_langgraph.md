# Workflow LangGraph V3

Le workflow V3 transforme une question documentaire en réponse sourcée, consulte au plus deux outils MCP de lecture, puis prépare un brouillon de signalement. Aucune création de signalement n'est possible sans approbation humaine du contenu exact.

## Graphe

```mermaid
flowchart TD
    A[verify_access] --> B[analyze_request]
    B --> C[retrieve_sources]
    C -->|abstention ou clarification sans cible MCP| F[finalize]
    C --> D[maybe_mcp_history]
    D -->|abstention| F
    D --> E[compose_response]
    E --> G[verify_response]
    G -->|pas de brouillon| F
    G -->|report_proposed| H[approval_gate]
    H -. interruption .-> I[(attente humaine)]
    I --> J[resume_decision]
    J -->|approve| K[call_create_report]
    J -->|edit| H
    J -->|reject| F
    K --> F
```

## Rôle des nœuds

| Nœud | Action |
|---|---|
| `verify_access` | Vérifie le rôle `user` ou `moderator` transmis par l'API ; l'identité reste hors de l'état. |
| `analyze_request` | Repère `listing_xxx`, `seller_xxx` et une demande de signalement. |
| `retrieve_sources` | Appelle le RAG V1/V2 existant et copie signaux, citations et incertitudes. |
| `maybe_mcp_history` | Consulte au plus `MAX_MCP_CALLS` outils MCP de lecture, y compris après une abstention RAG si un identifiant explicite existe ; les résultats sont des données. |
| `compose_response` | Prépare un brouillon lié à l'annonce lorsque des signaux documentés existent. |
| `verify_response` | Filtre les formulations interdites et supprime les citations d'une abstention. |
| `approval_gate` | Interrompt le graphe avec le contenu exact et son empreinte SHA-256. |
| `resume_decision` | Traite `approve`, `edit` ou `reject` ; toute édition repasse par `approval_gate`. |
| `call_create_report` | Demande au serveur MCP de créer le signalement avec le jeton lié au contenu approuvé. |
| `finalize` | Écrit la trace et journalise l'exécution. |

## État et secrets

L'état LangGraph contient la question, les signaux, les citations, les compteurs et le brouillon. Il ne contient ni jeton d'identité, ni jeton d'approbation, ni clé d'API. Le jeton d'approbation est généré par l'API au moment de `POST /drafts/{id}/approve`, stocké dans `DraftStore`, puis récupéré par le seul callable `report_creator` au moment de l'appel MCP. Les checkpoints SQLite ne contiennent donc aucun secret utilisable.

## Budgets

- `MAX_MCP_CALLS=3` : la lecture MCP et la création partagent le même compteur.
- `MAX_MODEL_CALLS=6` : hérité de V1, appliqué au RAG.
- `MAX_GRAPH_STEPS=20` : garde-fou contre les cycles.
- `REQUEST_TIMEOUT_S=60` : temps automatique, hors attente humaine ; `waiting_ms` est soustrait du temps écoulé.
- `MAX_IMAGES` et tailles d'images : hérités de V2A.

## Statuts

`answered`, `needs_clarification`, `abstained`, `report_proposed`, `report_created`, `report_rejected`.

`report_proposed` exige un `proposed_action` ; `report_created` conserve l'action approuvée ; `report_rejected` interdit toute action. Les sorties sont validées par `AnswerV3`.

## API associée

- `POST /ask` : lance le graphe et renvoie `thread_id`, `draft_id` si un brouillon existe, et la trace.
- `GET /drafts/{id}` : lit le brouillon sans jeton.
- `POST /drafts/{id}/approve` : lie le jeton au contenu exact, puis reprend le graphe.
- `POST /drafts/{id}/reject` : refuse sans générer de jeton.
- `POST /drafts/{id}/edit` : modifie le contenu, incrémente la version et exige une nouvelle approbation.
