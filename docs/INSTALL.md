# Installation — SafeAnnonce

> Date du test : 2026-11-30. Ce rapport consigne une tentative réelle d'installation dans un environnement Python propre, hors du dépôt. Les résultats négatifs sont conservés tels quels.

## 1. Environnement observé

| Élément | Valeur observée |
|---|---|
| `python --version` global | `Python 3.14.0` |
| `py -3.12 --version` | `Python 3.12.10` |
| Environnement propre utilisé | `C:\Users\user\AppData\Local\Temp\opencode\clean_venv` |
| Python du venv propre | `3.12.10` |
| pip du venv propre | `25.0.1` |
| Espace libre initial | `1 112 788 992` octets (environ 1,11 Go) |
| Espace libre après échec | `272 633 856` octets, puis `270 225 408` octets |
| Taille du venv propre partiel | 629,59 Mio |
| Taille du cache pip mesuré | 389,89 Mio |

Le `python` global pointe vers 3.14.0 : les commandes du projet doivent utiliser `py -3.12` ou l'interpréteur explicite du venv.

## 2. Commandes exécutées et résultats

### 2.1 Création du venv propre

```powershell
& "C:\Users\user\AppData\Local\Programs\Python\Python312\python.exe" -m venv "C:\Users\user\AppData\Local\Temp\opencode\clean_venv"
```

Résultat : venv créé, Python 3.12.10 et pip 25.0.1 confirmés.

### 2.2 Installation depuis `requirements.txt`

```powershell
& "C:\Users\user\AppData\Local\Temp\opencode\clean_venv\Scripts\python.exe" -m pip install -r "C:\Users\user\Desktop\RAG\requirements.txt"
```

Échec réel :

```text
ERROR: Could not find a version that satisfies the requirement torch==2.15.0+cpu (from versions: 2.15.0)
ERROR: No matching distribution found for torch==2.15.0+cpu
```

Cause observée : l'index PyPI par défaut expose `2.15.0` mais pas la variante locale `2.15.0+cpu`. Le README initial utilisait cette commande : il est corrigé pour utiliser l'index PyTorch CPU puis le lock.

### 2.3 Installation de PyTorch depuis l'index CPU

Première tentative avec le cache pip :

```powershell
& "C:\Users\user\AppData\Local\Temp\opencode\clean_venv\Scripts\python.exe" -m pip install --index-url https://download.pytorch.org/whl/cpu "torch==2.15.0+cpu"
```

Échec réel : la validation du hash d'une roue téléchargée a échoué. Le message détaillé n'a pas été conservé dans la sortie visible ; seul le type d'erreur est affirmé ici.

Nouvelle tentative sans cache :

```powershell
& "C:\Users\user\AppData\Local\Temp\opencode\clean_venv\Scripts\python.exe" -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch==2.15.0+cpu"
```

Résultat : succès. Vérification :

```text
PYTHON=3.12.10
TORCH=2.15.0+cpu
```

Un avertissement NumPy mineur est émis par PyTorch parce que NumPy n'était pas encore installé à ce stade.

### 2.4 Installation depuis `requirements.lock.txt`

```powershell
& "C:\Users\user\AppData\Local\Temp\opencode\clean_venv\Scripts\python.exe" -m pip install -r "C:\Users\user\Desktop\RAG\requirements.lock.txt"
```

Échec réel pendant les téléchargements :

```text
OSError: [Errno 28] No space left on device
```

État après l'échec : 11 distributions seulement présentes sur les 133 exigées par le lock ; 122 manquantes. `pip check` répond `No broken requirements found`, ce qui signifie seulement qu'aucune dépendance installée n'est cassée : ce n'est pas une preuve d'installation complète.

Les étapes suivantes n'ont donc **pas** pu être validées depuis l'environnement propre : génération du corpus, ingestion, génération des images, téléchargement du reranker et suite pytest.

## 3. Procédure à utiliser avec suffisamment d'espace disque

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.15.0+cpu
.\.venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements.lock.txt
.\.venv\Scripts\python.exe -m pip check
copy .env.example .env
.\.venv\Scripts\python.exe scripts/build_corpus.py
.\.venv\Scripts\python.exe scripts/ingest.py
.\.venv\Scripts\python.exe tools/generate_images.py
.\.venv\Scripts\python.exe scripts/download_reranker.py
.\.venv\Scripts\python.exe -m pytest -q
```

La suite de sécurité par thème se lance depuis PowerShell :

```powershell
powershell -File .\scripts\run_security_tests.ps1
```

## 4. Ce qui reste à confirmer

- Relancer la procédure ci-dessus après avoir libéré de l'espace disque.
- Confirmer que les 63 tests passent dans ce nouvel environnement propre.
- Confirmer que `scripts/run_security_tests.ps1` passe dans ce nouvel environnement.
- Le venv propre utilisé pour ce diagnostic a été supprimé après relevé des résultats ; l'espace libre est remonté à 945,74 Mio, sans nouvelle tentative d'installation complète.
- Le venv de travail existant `C:\Users\user\Desktop\RAG\.venv` reste l'environnement de référence pour les mesures déjà rapportées ; il ne doit pas être confondu avec le venv propre utilisé pour ce diagnostic.
