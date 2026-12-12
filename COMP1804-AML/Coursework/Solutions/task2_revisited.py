"""Task 2 revisited: is the clarity prototype better than guessing?

The submitted notebook (code_comp1804.ipynb) trained a neural network on 76
labelled paragraphs. Its validation loss stayed at 0.693, the loss of a model
that always answers 0.5, and it was never compared with a baseline. This
script, written in December 2026, repeats the task with an evaluation that can
answer the client's question:

  * a majority-class baseline,
  * logistic regression on TF-IDF features,
  * logistic regression on pre-trained GloVe word embeddings, with and
    without a regularisation strength chosen by inner cross-validation,
  * repeated stratified cross-validation, because 100 labelled rows are too
    few for a single train/test split to mean much.

It also checks the labels themselves. Nine rows were labelled by the client.
The other 100 were labelled in the notebook by a rule: a paragraph is
"not_clear_enough" when more than 25% of its words are difficult words.

Run from this folder:

    pip install pandas scikit-learn gensim
    python task2_revisited.py

The first run downloads the GloVe vectors (about 130 MB) through gensim.
"""

import re
from pathlib import Path

import gensim.downloader as api
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import GridSearchCV, RepeatedStratifiedKFold, cross_val_predict, cross_validate
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

SEED = 42
DATASETS = Path(__file__).resolve().parent.parent / "Datasets"
LABELS = ["clear_enough", "not_clear_enough"]
TOKEN = re.compile(r"[a-z]+")

# Regularisation strengths to try. scikit-learn 1.10 renamed the parameter C
# of LogisticRegression to alpha, where alpha = 1 / C.
STRENGTHS = [1000, 300, 100, 30, 10, 1]
if "alpha" in LogisticRegression().get_params():
    STRENGTH_GRID = {"alpha": STRENGTHS}
else:
    STRENGTH_GRID = {"C": [1 / strength for strength in STRENGTHS]}


def load_data():
    """Return the 100 rule-labelled rows and the 9 rows labelled by the client."""
    rule = pd.read_csv(DATASETS / "labeled_dataset.csv")
    original = pd.read_csv(DATASETS / "Downloads" / "comp1804_coursework_dataset_23-24.csv")
    client = original[original["text_clarity"].notna()].copy()
    assert not set(rule["par_id"]) & set(client["par_id"]), "the two labelled sets overlap"
    return rule, client


def difficult_word_ratio(frame):
    return (frame["difficult_words"] / frame["lexicon_count"]).to_numpy().reshape(-1, 1)


def rule_label(frame):
    """The labelling rule used in the notebook."""
    ratio = difficult_word_ratio(frame).ravel()
    return np.where(ratio > 0.25, "not_clear_enough", "clear_enough")


def make_embedder(vectors):
    """Turn paragraphs into the mean of the GloVe vectors of their words."""

    def embed(paragraphs):
        rows = []
        for text in paragraphs:
            words = [w for w in TOKEN.findall(str(text).lower()) if w in vectors.key_to_index]
            rows.append(vectors[words].mean(axis=0) if words else np.zeros(vectors.vector_size))
        return np.vstack(rows)

    return FunctionTransformer(embed)


def main():
    rule, client = load_data()
    X_text, y = rule["paragraph"], rule["text_clarity"]

    print("Labelled data")
    print(f"  rule-labelled rows:   {len(rule)} ({(y == LABELS[0]).sum()} clear, {(y == LABELS[1]).sum()} not clear)")
    print(f"  client-labelled rows: {len(client)}")
    agree = (rule_label(client) == client["text_clarity"].to_numpy()).sum()
    print(f"  the labelling rule agrees with the client on {agree} of {len(client)} rows")
    print()

    vectors = api.load("glove-wiki-gigaword-100")
    models = {
        "Majority class (baseline)": (DummyClassifier(strategy="most_frequent"), X_text),
        "TF-IDF + logistic regression": (
            make_pipeline(TfidfVectorizer(stop_words="english"), LogisticRegression(max_iter=1000)),
            X_text,
        ),
        "GloVe mean vector + logistic regression": (
            make_pipeline(make_embedder(vectors), StandardScaler(), LogisticRegression(max_iter=1000)),
            X_text,
        ),
        # The same model with stronger regularisation, chosen inside each training fold.
        "GloVe mean vector + regularised logistic regression": (
            make_pipeline(
                make_embedder(vectors),
                StandardScaler(),
                GridSearchCV(LogisticRegression(max_iter=1000), STRENGTH_GRID, cv=5),
            ),
            X_text,
        ),
        # Not a fair model: the rule was computed from this very column.
        "Difficult-word ratio only (the rule's own input)": (
            make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
            difficult_word_ratio(rule),
        ),
    }

    cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=SEED)
    print("Cross-validation on the 100 rule-labelled rows (5 folds, repeated 10 times)")
    print(f"  {'model':<52} {'train acc':>9} {'test acc':>9} {'std':>6} {'macro F1':>9}")
    for name, (model, X) in models.items():
        scores = cross_validate(model, X, y, cv=cv, scoring=["accuracy", "f1_macro"], return_train_score=True)
        print(
            f"  {name:<52} {scores['train_accuracy'].mean():>9.3f} {scores['test_accuracy'].mean():>9.3f}"
            f" {scores['test_accuracy'].std():>6.3f} {scores['test_f1_macro'].mean():>9.3f}"
        )
    print()

    glove_model, _ = models["GloVe mean vector + regularised logistic regression"]
    single_cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=1, random_state=SEED)
    predicted = cross_val_predict(glove_model, X_text, y, cv=single_cv)
    matrix = confusion_matrix(y, predicted, labels=LABELS)
    print("Regularised GloVe model, out-of-fold predictions for the 100 rows (one pass of 5 folds)")
    print(f"  {'':<26} predicted clear  predicted not clear")
    for label, row in zip(LABELS, matrix):
        print(f"  actual {label:<19} {row[0]:>15} {row[1]:>20}")
    print()

    glove_model.fit(X_text, y)
    client_predicted = glove_model.predict(client["paragraph"])
    correct = (client_predicted == client["text_clarity"].to_numpy()).sum()
    print("Regularised GloVe model trained on the 100 rule-labelled rows, tested on the client's own labels")
    print(f"  correct on {correct} of {len(client)} rows")


if __name__ == "__main__":
    main()
