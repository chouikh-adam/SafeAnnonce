# PHASE 4 — tentative Docker Compose et repli local

## État

La PHASE 4 Docker n'est **pas validée**. Le build a été interrompu par la règle de surveillance disque.

- Docker/Compose détectés au départ : `Docker 29.9.3`, `Compose v5.7.1`, daemon `overlayfs`, `7` conteneurs existants.
- Images figées choisies : `python:3.12.10-slim-bookworm`, `qdrant/qdrant:v1.15.5` ; manifests vérifiés.
- Espace libre initial : `9,678 GiB` ; avant build : `9,636 GiB`.
- Commande lancée : `docker compose up --build -d` avec surveillance toutes les 5 s et arrêt sous `4 GiB`.
- Le seuil a été franchi pendant le téléchargement/extraction des couches ; arrêt automatique déclenché.
- Après arrêt : espace libre `0,016 GiB`, socket Docker inaccessible (`pipe/dockerDesktopLinuxEngine` introuvable).
- Durée totale non mesurée : l'arrêt d'urgence a interrompu la séquence avant l'impression du chronomètre.
- Aucun fichier ni conteneur de l'autre application TP2 n'a été modifié volontairement. Le daemon étant devenu inaccessible, l'état final des conteneurs n'a pas pu être relu.
- Journaux conservés : `eval/phase4_compose_up.log`, `eval/phase4_compose_up.err.log`.

## Vérifications avant Docker

- `python -m compileall -q src mcp_server app scripts` : OK.
- `pytest -q` : `63 passed`.
- `docker compose config --quiet` : OK.
- Ports hôtes `8010`, `8510`, `6334`, `8766` libres avant lancement.

## Fichiers ajoutés

- `Dockerfile` : image applicative figée sur Python 3.12.10, Tesseract local.
- `.dockerignore` : exclut secrets, caches, données lourdes et livrables non nécessaires.
- `docker-compose.yml` : `qdrant`, `mcp_server`, `api`, `ui` ; Ollama reste sur l'hôte via `host.docker.internal`.
- `.env.example` : `QDRANT_URL`, `MCP_URL`, ports hôtes et cache Hugging Face.
- `scripts/run_phase4_local.ps1` : lancement local sans Docker.

## Modifications applicatives

- `src/config.py` : ajout de `QDRANT_URL`.
- `src/ingestion.py` : `QdrantClient(url=...)` en mode service, local path conservé sinon.
- `mcp_server/config.py` : ajout de `MCP_URL`.
- `mcp_server/client.py` : branche `streamable-http`, mode mémoire conservé par défaut.

## Repli local testé

Le script a été lancé une seule fois, après le contrôle d'intégrité et les tests :

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_phase4_local.ps1
```

- Démarrage local : `api=8010`, `ui=8510`, `mcp=8766`, Qdrant local, sans Docker.
- API : `GET /health` a répondu `status=ok` et a listé les trois outils MCP.
- Streamlit : `GET /` a répondu `HTTP 200`.
- MCP distant : `get_seller_history("seller_001")` a répondu `HTTP 200` via `streamable-http`.
- Les trois processus lancés ont ensuite été arrêtés ; les ports `8010`, `8510` et `8766` sont redevenus libres.

## Conditions pour reprendre Docker

1. Libérer au moins 6 GiB puis rétablir le daemon Docker.
2. Vérifier que les conteneurs TP2 sont toujours dans leur état initial.
3. Reprendre uniquement avec `docker compose up --build -d` et la même surveillance disque.
