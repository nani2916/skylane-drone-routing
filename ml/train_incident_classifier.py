"""
Fine-tune YOUR OWN LLM: a DistilBERT transformer that classifies UAS incident
logs into {Navigation, Comms, Power, Deconfliction, Sensor, Weather}.

This is a real fine-tune (you own the weights) — not an API call. Reads the
labeled incident text from the DuckDB warehouse, trains, evaluates
(accuracy + macro-F1), and saves the model to MODEL_DIR. CPU-friendly.
"""
import os
import duckdb, numpy as np, pandas as pd
from datasets import Dataset
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, f1_score, classification_report
from transformers import (AutoTokenizer, AutoModelForSequenceClassification,
                          TrainingArguments, Trainer)
from simulation.config import CFG

BASE_MODEL = "distilbert-base-uncased"

def load():
    con = duckdb.connect(CFG.warehouse, read_only=True)
    df = con.execute("SELECT text, category FROM raw.incidents").df()
    con.close()
    labels = sorted(df["category"].unique())
    l2i = {l: i for i, l in enumerate(labels)}
    df["label"] = df["category"].map(l2i)
    return df, labels, l2i

def metrics(p):
    logits, y = p
    pred = np.argmax(logits, -1)
    return {"accuracy": accuracy_score(y, pred),
            "f1_macro": f1_score(y, pred, average="macro")}

def main():
    df, labels, l2i = load()
    i2l = {i: l for l, i in l2i.items()}
    tr, ev = train_test_split(df, test_size=0.2, stratify=df["label"], random_state=42)
    tok = AutoTokenizer.from_pretrained(BASE_MODEL)
    f = lambda b: tok(b["text"], truncation=True, padding="max_length", max_length=48)
    tr_ds = Dataset.from_pandas(tr[["text","label"]]).map(f, batched=True)
    ev_ds = Dataset.from_pandas(ev[["text","label"]]).map(f, batched=True)
    model = AutoModelForSequenceClassification.from_pretrained(
        BASE_MODEL, num_labels=len(labels), id2label=i2l, label2id=l2i)
    args = TrainingArguments(output_dir="./ml/model/_ckpt", num_train_epochs=3,
        per_device_train_batch_size=16, per_device_eval_batch_size=32,
        eval_strategy="epoch", save_strategy="no", logging_steps=25, report_to="none")
    trainer = Trainer(model=model, args=args, train_dataset=tr_ds,
                      eval_dataset=ev_ds, compute_metrics=metrics)
    trainer.train()
    print("Eval:", trainer.evaluate())
    preds = np.argmax(trainer.predict(ev_ds).predictions, -1)
    print(classification_report(ev["label"], preds, target_names=labels))
    out = os.getenv("MODEL_DIR", "./ml/model/incident-classifier")
    os.makedirs(out, exist_ok=True)
    trainer.save_model(out); tok.save_pretrained(out)
    print(f"Saved your incident-classifier -> {out}")

if __name__ == "__main__":
    main()
