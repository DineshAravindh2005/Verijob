"""Train and evaluate the VERIJOB AI TF-IDF + Logistic Regression model."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from .preprocess import compose_feature_text

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATASET_PATH = BASE_DIR / "dataset" / "job_fraud_dataset.csv"
DEFAULT_MODEL_PATH = Path(__file__).resolve().parent / "artifacts" / "fraud_model.joblib"
DEFAULT_METRICS_PATH = BASE_DIR / "dataset" / "model_metrics.json"


def load_training_rows(dataset_path: Path) -> tuple[list[str], list[int]]:
    """Read labeled job postings from CSV and return feature texts & labels."""
    texts: list[str] = []
    labels: list[int] = []
    with dataset_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            text = compose_feature_text(
                job_title=row.get("job_title", ""),
                company_name=row.get("company_name", ""),
                salary_text=row.get("salary_text", ""),
                recruiter_contact=row.get("recruiter_contact", ""),
                description_text=row.get("description_text", ""),
            )
            texts.append(text)
            labels.append(int(row["label"]))
    return texts, labels


def train_and_save_model(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    model_path: Path = DEFAULT_MODEL_PATH,
    metrics_path: Path = DEFAULT_METRICS_PATH,
) -> dict:
    """Train TF-IDF + LogisticRegression classifier, evaluate on test split, and persist."""
    if not dataset_path.exists():
        from dataset.build_dataset import generate_dataset

        generate_dataset(dataset_path)

    texts, labels = load_training_rows(dataset_path)
    if len(texts) < 20:
        raise ValueError("Dataset must contain at least 20 labeled records.")

    x_train, x_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.20, random_state=42, stratify=labels
    )

    pipeline = Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    max_features=6000,
                    sublinear_tf=True,
                    min_df=2,
                    stop_words="english",
                ),
            ),
            (
                "clf",
                LogisticRegression(
                    C=1.8,
                    max_iter=1000,
                    class_weight="balanced",
                    random_state=42,
                ),
            ),
        ]
    )
    pipeline.fit(x_train, y_train)

    y_pred = pipeline.predict(x_test)
    y_prob = pipeline.predict_proba(x_test)[:, 1]

    vec = pipeline.named_steps["tfidf"]
    clf = pipeline.named_steps["clf"]
    feature_names = vec.get_feature_names_out()
    coefs = clf.coef_[0]
    top_fraud_idx = coefs.argsort()[-12:][::-1]
    top_legit_idx = coefs.argsort()[:12]

    metrics = {
        "model_name": "TF-IDF (1-2 gram) + LogisticRegression",
        "dataset_path": str(dataset_path.name),
        "total_samples": len(texts),
        "train_samples": len(x_train),
        "test_samples": len(x_test),
        "fraud_samples": sum(labels),
        "legit_samples": len(labels) - sum(labels),
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
        "top_fraud_tokens": [
            {"token": str(feature_names[i]), "weight": round(float(coefs[i]), 4)}
            for i in top_fraud_idx
        ],
        "top_legit_tokens": [
            {"token": str(feature_names[i]), "weight": round(float(coefs[i]), 4)}
            for i in top_legit_idx
        ],
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
    }

    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, model_path)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    report = train_and_save_model()
    print(json.dumps(report, indent=2))
