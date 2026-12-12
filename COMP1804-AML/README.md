# COMP1804 - Applied Machine Learning

Coursework and lab notebooks for the Applied Machine Learning module of the MSc Data Science at the University of Greenwich. The work is in Python with scikit-learn, imbalanced-learn and Keras.

## Coursework

The coursework is a consulting scenario. A non-profit called NotTheRealWikipedia wants to analyse paragraphs added to its site, and supplies 9,347 paragraphs with their topics. The full brief is in [Coursework/Docs/coursework.md](Coursework/Docs/coursework.md).

| Task | Question | Result |
| --- | --- | --- |
| 1. Topic classification | Can a model tell which of five topics a paragraph is about? | Logistic regression on TF-IDF features: 92.6% accuracy on 1,837 held-out paragraphs, against 31.7% for always predicting the most common topic |
| 2. Text clarity prototype | Can a model tell whether a paragraph is written clearly enough, when only nine paragraphs are labelled? | The submitted neural network did not learn. A re-test with pre-trained GloVe embeddings reaches 77.9% in cross-validation against a 50.0% baseline, on labels that turn out not to match the client's idea of clarity |

The write-up is [Coursework/Reports/Report.md](Coursework/Reports/Report.md). It was submitted in March 2024 and revised in December 2026 to add the notebook's results and correct statements that the code did not support. Its last section lists the changes.

| File | Contents |
| --- | --- |
| `Coursework/Solutions/code_comp1804.ipynb` | The submitted notebook, with both tasks and their saved output |
| `Coursework/Solutions/task2_revisited.py` | The December 2026 re-test of Task 2 against a baseline |
| `Coursework/Solutions/task2_revisited_results.txt` | The output of that script |
| `Coursework/Solutions/completed_dataset.csv` | The dataset with missing topics and clarity labels filled in by the submitted models |
| `Coursework/Datasets` | The client's dataset and the intermediate files the notebook writes |

### Running it

The re-test needs three packages and downloads the GloVe vectors, about 130 MB, on its first run.

```bash
cd Coursework/Solutions
pip install pandas scikit-learn gensim
python task2_revisited.py
```

The notebook needs the packages in [Coursework/Docs/requirements.txt](Coursework/Docs/requirements.txt). Before the first run, `Coursework/WordEmbeddings/download.py` fetches the Word2Vec vectors and a sentence embedding model, a download of more than 1.5 GB.

## Weekly labs

| Week | Contents |
| --- | --- |
| 1 | Introductions to Python, pandas and Matplotlib |
