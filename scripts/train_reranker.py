import json
import os
import random
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import torch
from torch.utils.data import DataLoader, Dataset

from src.config import get_settings

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data/reranker/dataset_v2b.json"
SPLITS = ROOT / "data/reranker/splits_v2b.json"
OUTPUT = ROOT / "models/reranker_ft_v1"
FICHE = ROOT / "docs/reranker_ft_v1.md"
SEED = 42
EPOCHS = 2
BATCH_SIZE = 8
LEARNING_RATE = 2e-5
MAX_SECONDS = 3600


class PairDataset(Dataset):
    def __init__(self, pairs: list[list[str]], labels: list[float], tokenizer, max_length: int) -> None:
        encoded = tokenizer(pairs, truncation=True, padding="max_length", max_length=max_length)
        self.features = {key: encoded[key] for key in ("input_ids", "attention_mask", "token_type_ids") if key in encoded}
        self.labels = labels

    def __len__(self) -> int:
        return len(self.labels)

    def __getitem__(self, index: int):
        features = {key: values[index] for key, values in self.features.items()}
        return features, self.labels[index]


def collate(batch):
    features = {key: torch.tensor([item[0][key] for item in batch]) for key in batch[0][0]}
    labels = torch.tensor([item[1] for item in batch], dtype=torch.float)
    return features, labels


def pairwise_accuracy(model, tokenizer, items: list[dict], max_length: int, batch_size: int) -> float:
    pairs = []
    for item in items:
        pairs.append([item["question"], item["passage_positif"]])
        pairs.append([item["question"], item["passage_negatif"]])
    encoded = tokenizer(pairs, truncation=True, padding="max_length", max_length=max_length, return_tensors="pt")
    scores = []
    model.eval()
    with torch.no_grad():
        for start in range(0, len(pairs), batch_size):
            batch = {key: value[start : start + batch_size] for key, value in encoded.items()}
            scores.extend(model(**batch).logits.squeeze(-1).tolist())
    correct = sum(scores[index] > scores[index + 1] for index in range(0, len(scores), 2))
    return correct / max(1, len(items))


def log_tracking(params: dict, metrics: dict, model_path: Path) -> str:
    try:
        os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
        import mlflow

        mlflow.set_tracking_uri((ROOT / "mlruns").as_uri())
        mlflow.set_experiment("safeannonce_v2b")
        with mlflow.start_run(run_name="reranker_ft_v1"):
            mlflow.log_params(params)
            mlflow.log_metrics(metrics)
            mlflow.set_tag("model_path", str(model_path))
        return "mlflow"
    except Exception as exc:
        fallback = ROOT / "mlruns_local" / "reranker_ft_v1.json"
        fallback.parent.mkdir(parents=True, exist_ok=True)
        fallback.write_text(
            json.dumps(
                {"params": params, "metrics": metrics, "error": f"{type(exc).__name__}: {exc}"},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        return f"fallback:{type(exc).__name__}"


def main() -> None:
    settings = get_settings()
    random.seed(SEED)
    torch.manual_seed(SEED)
    torch.set_num_threads(max(1, os.cpu_count() or 1))

    items = json.loads(DATASET.read_text(encoding="utf-8"))
    splits = json.loads(SPLITS.read_text(encoding="utf-8"))
    train_items = [item for item in items if item["split"] == "train"]
    val_items = [item for item in items if item["split"] == "validation"]

    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(settings.reranker_base_model)
    model = AutoModelForSequenceClassification.from_pretrained(settings.reranker_base_model, num_labels=1)
    model.config.num_labels = 1

    pairs: list[list[str]] = []
    labels: list[float] = []
    for item in train_items:
        pairs.append([item["question"], item["passage_positif"]])
        labels.append(1.0)
        pairs.append([item["question"], item["passage_negatif"]])
        labels.append(0.0)

    dataset = PairDataset(pairs, labels, tokenizer, settings.reranker_max_length)
    generator = torch.Generator()
    generator.manual_seed(SEED)
    loader = DataLoader(
        dataset,
        batch_size=BATCH_SIZE,
        shuffle=True,
        collate_fn=collate,
        generator=generator,
    )
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE)
    loss_function = torch.nn.BCEWithLogitsLoss()
    started = time.perf_counter()
    history = []
    best_accuracy = -1.0

    for epoch in range(1, EPOCHS + 1):
        model.train()
        running_loss = 0.0
        for features, batch_labels in loader:
            outputs = model(**features)
            loss = loss_function(outputs.logits.squeeze(-1), batch_labels)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            running_loss += float(loss.item())
        accuracy = pairwise_accuracy(
            model, tokenizer, val_items, settings.reranker_max_length, settings.reranker_batch_size
        )
        elapsed = int(time.perf_counter() - started)
        history.append(
            {"epoch": epoch, "loss": running_loss / max(1, len(loader)), "val_accuracy": accuracy, "elapsed_s": elapsed}
        )
        if accuracy > best_accuracy:
            best_accuracy = accuracy
            if OUTPUT.exists():
                shutil.rmtree(OUTPUT)
            OUTPUT.parent.mkdir(parents=True, exist_ok=True)
            model.save_pretrained(OUTPUT)
            tokenizer.save_pretrained(OUTPUT)
        if elapsed >= MAX_SECONDS:
            break

    params = {
        "base_model": settings.reranker_base_model,
        "seed": SEED,
        "epochs": EPOCHS,
        "batch_size": BATCH_SIZE,
        "learning_rate": LEARNING_RATE,
        "max_length": settings.reranker_max_length,
        "train_examples": len(train_items),
        "validation_examples": len(val_items),
    }
    metrics = {
        "best_val_pairwise_accuracy": best_accuracy,
        "last_val_pairwise_accuracy": history[-1]["val_accuracy"] if history else 0.0,
        "training_seconds": int(time.perf_counter() - started),
        "stopped_by_time_budget": int(time.perf_counter() - started >= MAX_SECONDS),
    }
    tracking = log_tracking(params, metrics, OUTPUT)

    lines = [
        "# Fiche modèle — reranker_ft_v1",
        "",
        f"- Base : `{settings.reranker_base_model}`",
        f"- Graine : {SEED} ; époques maximales : {EPOCHS} ; lots : {BATCH_SIZE} ; lr : {LEARNING_RATE} ; max_length : {settings.reranker_max_length}.",
        f"- Exemples : {len(train_items)} train, {len(val_items)} validation ; documents réservés exclus.",
        f"- Meilleure exactitude par paires en validation : **{best_accuracy:.1%}**.",
        f"- Durée : {metrics['training_seconds']} s ; limite 60 min {'atteinte' if metrics['stopped_by_time_budget'] else 'non atteinte'}.",
        f"- Suivi : `{tracking}`.",
        f"- Poids : `{OUTPUT}` (hors Git).",
        "",
        "## Historique",
        "",
        "| Époque | Perte | Exactitude validation | Secondes |",
        "|---|---:|---:|---:|",
    ]
    for row in history:
        lines.append(f"| {row['epoch']} | {row['loss']:.4f} | {row['val_accuracy']:.1%} | {row['elapsed_s']} |")
    lines.extend(
        [
            "",
            "## Limites",
            "",
            "- L’exactitude par paires mesure uniquement le classement de la bonne section contre un négatif miné.",
            "- Aucune mesure ici ne prouve une amélioration de la qualité des réponses : voir `eval/results_v2b.md`.",
            "- Les 50 exemples de revue humaine doivent rester signalés comme non vérifiés tant qu’ils n’ont pas été relus.",
            "",
        ]
    )
    FICHE.write_text("\n".join(lines), encoding="utf-8")
    print(f"Modèle : {OUTPUT}")
    print(f"Fiche : {FICHE}")


if __name__ == "__main__":
    main()
