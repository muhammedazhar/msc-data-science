# COMP1804 Applied Machine Learning: Coursework Report

Submitted 25 March 2024. Revised December 2026.

> **About this revision.** The report was submitted as a Word document without any figures from the notebook. This version adds the results that the notebook saved, and corrects the statements that did not match what the code does. Section 5 was rewritten after the Task 2 prototype was tested again. The [revision note](#revision-note-december-2026) at the end lists what changed.

## Executive summary

This report explores the use of machine learning to improve the online content of NotTheRealWikipedia. It covers two tasks set by the client.

The first is a topic classifier. A logistic regression model on TF-IDF features sorts paragraphs into five topics with 92.6% accuracy on 1,837 held-out paragraphs. A model that always answers with the most common topic scores 31.7%. The classifier meets the client's three success criteria.

The second is a prototype that predicts whether a paragraph is written clearly enough. The submitted neural network did not learn: its validation loss stayed at 0.693, which is the loss of a model that always answers 0.5. A re-test with pre-trained word embeddings reaches 77.9% accuracy in cross-validation against 50.0% for the majority class. That result has a limit that matters more than the score. The 100 training labels came from a rule about difficult words, and that rule agrees with the client's own labels on only 5 of 9 paragraphs. The prototype is not ready to reject anyone's edits.

## 1. Data exploration and assessment

The exploratory analysis of the NotTheRealWikipedia dataset aimed to uncover its characteristics and the challenges it poses for machine learning.

### Dataset overview

The dataset holds 9,347 paragraphs on five topics: artificial intelligence, movies about artificial intelligence, programming, philosophy and biographies. Each row also has a combined entity flag (whether the text mentions a person, an organisation or a product), two lexical counts (words and difficult words), the gender of the last editor and, for nine rows only, a clarity label.

### Key insights

- **Topic distribution.** Four topics are well represented and one is not. Biographies make up 31.6% of the rows, philosophy 27.8%, programming 21.3% and artificial intelligence 16.9%. Movies about artificial intelligence make up 1.8%, which is 167 paragraphs.
- **Entity references.** About 69% of paragraphs mention at least one entity. The most common combination is an organisation together with a person.
- **Lexical features.** Paragraph length and the share of difficult words vary widely, which affects how well a model generalises.

### Challenges

- **Missing data.** 61 rows have no topic, 18 have no difficult-word count and 24 have the entity flag set to "data missing".
- **Inconsistent labels.** Topic names appear in two spellings, for example "Philosophy" and "philosophy".
- **Class imbalance.** The movies topic is about 18 times smaller than the largest topic.
- **Other languages.** A small number of paragraphs are not in English.

## 2. Data splitting and cleaning

### Data cleaning

| Step | Rows left |
| --- | --- |
| Loaded | 9,347 |
| Rows with a missing topic or difficult-word count removed | 9,268 |
| Rows with "data missing" in the entity flag removed | 9,244 |
| Paragraphs not detected as English removed | 9,184 |

Topic names were converted to lower case, which merges the two spellings. The notebook also produces a cleaned and tokenised copy of each paragraph, but the final model reads the original paragraph text.

Rows with missing values were removed and not imputed. They are under 1% of the data, so removing them costs little and avoids inventing values. After the model was trained, it was used to predict the topic of the 61 rows that had none, so that those rows could be used in Task 2.

### Data splitting

The data was split into training (80%, 7,347 paragraphs) and testing (20%, 1,837 paragraphs) sets, stratified by topic so that both sets keep the same topic shares. The 80/20 split leaves enough test data to evaluate the small topic: 33 of the test paragraphs are about movies. No separate validation set was held out, because model stability was checked with 5-fold cross-validation.

### Class imbalance

The imbalance was handled with the Synthetic Minority Over-sampling Technique (SMOTE). SMOTE sits inside the modelling pipeline, so it only ever resamples training data. The test set keeps its natural topic shares.

## 3. Data encoding

1. **Label encoding.** The topic was converted to integers with scikit-learn's `LabelEncoder`.
2. **TF-IDF vectorisation.** The paragraph text was turned into TF-IDF features with `TfidfVectorizer`, limited to the 3,000 most frequent terms after removing English stop words. TF-IDF gives more weight to words that are frequent in one paragraph and rare across the others.
3. **One-hot encoding.** The combined entity flag was encoded with `OneHotEncoder`, which gives one binary column per combination and assumes no order between them.

A `ColumnTransformer` applies each encoding to its own column. The encoders, SMOTE and the classifier are joined in one imbalanced-learn pipeline. Because the encoders are fitted inside the pipeline, the vocabulary and the resampling are learned from training data only, and the test set stays unseen.

## 4. Task 1: topic classification

### 4a. Model building

Logistic regression was chosen for its efficiency, simplicity and interpretability. It handles multiclass problems, works well on high-dimensional sparse text features, and gives a probability with each prediction.

| Component | Setting |
| --- | --- |
| Input features | `paragraph` and `has_entity`, as the client specified |
| TF-IDF | `stop_words='english'`, `max_features=3000` |
| Entity flag | One-hot encoded |
| Resampling | `SMOTE(sampling_strategy='auto', random_state=42)` |
| Classifier | `LogisticRegression(random_state=42, class_weight='balanced')` |
| Other classifier settings | scikit-learn defaults, including `C=1.0` |
| Split | 80% training and 20% test, stratified by topic |

The notebook can switch between five classifiers: a linear SVM, multinomial naive Bayes, logistic regression, a random forest and XGBoost. Only the logistic regression results were saved in the notebook, so this report makes no comparison between them. The regularisation strength was left at its default and no hyper-parameter search was run.

Balanced class weights and SMOTE both address the small movies topic. They stop the model from ignoring a class that is under 2% of the data.

### 4b. Model evaluation

| Topic | Precision | Recall | F1-score | Test paragraphs |
| --- | --- | --- | --- | --- |
| Artificial intelligence | 0.89 | 0.91 | 0.90 | 312 |
| Biographies | 0.95 | 0.93 | 0.94 | 583 |
| Movies about artificial intelligence | 0.97 | 0.85 | 0.90 | 33 |
| Philosophy | 0.90 | 0.92 | 0.91 | 515 |
| Programming | 0.96 | 0.95 | 0.95 | 394 |
| **Macro average** | 0.93 | 0.91 | 0.92 | 1,837 |

The model classifies 1,701 of the 1,837 test paragraphs correctly, an accuracy of 92.6%.

![Confusion matrix for the five topics](Images/Confusion-Matrix.png)

*Confusion matrix on the test set. The classes are numbered in alphabetical order: 0 artificial intelligence, 1 biographies, 2 movies about artificial intelligence, 3 philosophy, 4 programming.*

The largest confusions are between biographies and philosophy (30 biographies predicted as philosophy and 17 the other way) and between artificial intelligence and philosophy (16 each way). These topics share vocabulary: many philosophy paragraphs describe a person's life and ideas.

**Comparison with a trivial baseline.** The most common topic in the test set is biographies, with 583 of 1,837 paragraphs. A model that always predicts biographies is therefore right 31.7% of the time. The classifier's 92.6% is far above that.

**Overfitting.** Five-fold cross-validation over the whole dataset gives accuracies of 92.81%, 92.32%, 92.38%, 92.16% and 91.61%, a mean of 92.26%. That is within half a point of the test accuracy, so the result does not depend on one lucky split.

![Learning curve](Images/Learning-Curve.png)

*Learning curve. With all the training data, accuracy is about 97% on the training folds and about 92% on the validation folds.*

The gap of about five points between training and validation accuracy shows some overfitting, which is expected with 3,000 text features. The validation curve is still rising slowly, so more data would help a little.

### 4c. Task 1 conclusions

The model meets the client's three criteria.

| Criterion | Result |
| --- | --- |
| Better than a trivial baseline | Yes: 92.6% against 31.7% |
| Does not overfit to the training data | Yes, with a small gap: about 97% on training data and 92% on unseen data, and stable across five folds |
| No more than 10% of paragraphs misclassified into unrelated categories | Yes: 136 of 1,837 paragraphs (7.4%) are misclassified in total |

**Recommended metric.** The macro-averaged F1-score, 0.92 here. Accuracy is dominated by the three large topics. Macro F1 gives the movies topic the same weight as biographies, so a drop in a small topic shows up in the number the client tracks.

## 5. Task 2: text clarity classification prototype

### 5a. Ethical discussion

The client plans to reject edits automatically when the algorithm predicts that the text is not clear enough. This raises several risks.

- **Bias and fairness.** An algorithm that judges clarity may amplify biases in its training data. It could treat people unfairly because of their language proficiency, dialect or cultural style of expression.
- **Data and performance.** The diversity and quality of the training data decide how fair and accurate the algorithm is. With biased data or too little variety, content from under-represented groups is misclassified and rejected more often.
- **Transparency and accountability.** Automatic rejection raises the question of who is accountable for errors, and whether a contributor can find out why their work was refused.

Suggestions to reduce these risks:

- **Inclusive and diverse data.** Keep a dataset that covers many writing styles, dialects and backgrounds, and audit it regularly.
- **Human oversight.** Have human moderators review or override the algorithm's decisions, particularly in unclear cases.
- **Performance monitoring.** Track accuracy, recall and specificity for different groups of contributors, to find biases.
- **Transparency and feedback.** Explain decisions and offer an appeal process, and feed the appeals back into training.

The editor's gender is in the dataset. It was not used as a model input in either task.

### 5b. Data labelling

The client labelled nine paragraphs. For this prototype, the first 100 unlabelled paragraphs were labelled by a rule and not by reading them:

```text
difficult_words / lexicon_count > 0.25  →  not_clear_enough
otherwise                               →  clear_enough
```

The rule assumes that a larger share of difficult words makes a text less clear. It labels 50 of the 100 paragraphs as clear and 50 as not clear.

The rule can be checked against the nine paragraphs that the client labelled. It agrees with the client on 5 of them. Two paragraphs with more than 35% difficult words were labelled clear by the client, and one with under 24% was labelled not clear. The client's idea of clarity is evidently not the share of difficult words. This is the main limit of the prototype: the labels measure vocabulary difficulty, not clarity.

### 5c. Model building and evaluation

**The submitted prototype.** The notebook builds a neural network with two inputs. One input takes the mean of pre-trained Word2Vec vectors for the paragraph. The other takes structured features: a TF-IDF relevance score, a specificity score from spaCy's entity recognition, the Flesch Reading Ease score, a logical-flow score from sentence embeddings, the two lexical counts, the entity flag and the topic. Each input passes through a dense layer (128 and 64 units), the two are joined, and a further dense layer of 128 units feeds a sigmoid output. Dropout is 0.5, the loss is binary cross-entropy and the optimiser is Adam. The 109 labelled paragraphs were split into 76 for training, 16 for validation and 17 for testing.

This model did not learn. Over ten epochs the validation loss stayed between 0.6931 and 0.6932. A model that outputs 0.5 for every paragraph has a loss of ln 2 = 0.6931. Validation accuracy ended at 7 of 16. Test accuracy was 11 of 17 (64.7%). The test loss was 0.693 again, which shows the model was still answering 0.5, so 11 of 17 is within what guessing gives on so few paragraphs. The notebook did not compare the model with a baseline.

**Re-test.** In December 2026 the task was repeated with a smaller model and a stricter evaluation. The script is [`task2_revisited.py`](../Solutions/task2_revisited.py) and its output is in [`task2_revisited_results.txt`](../Solutions/task2_revisited_results.txt).

- The 100 rule-labelled paragraphs are used for training and testing. The nine client-labelled paragraphs are kept apart as a final check.
- Each model is scored with 5-fold stratified cross-validation repeated 10 times, because a single split of 100 rows gives test sets too small to trust.
- The advanced technique the client asked for is pre-trained word embeddings. Each paragraph becomes the mean of the 100-dimensional GloVe vectors of its words.
- The models never see the difficult-word and word counts, because the labels were computed from them.

| Model | Training accuracy | Test accuracy | Macro F1 |
| --- | --- | --- | --- |
| Majority class (baseline) | 0.500 | 0.500 | 0.333 |
| TF-IDF + logistic regression | 1.000 | 0.605 ± 0.092 | 0.599 |
| GloVe + logistic regression | 1.000 | 0.769 ± 0.089 | 0.766 |
| GloVe + regularised logistic regression | 0.910 | 0.779 ± 0.087 | 0.777 |

Test accuracy is the mean over the 50 test folds, with its standard deviation. In the last row the regularisation strength is chosen by a further cross-validation inside each training fold.

The pre-trained embeddings make the difference. TF-IDF features learned from 80 paragraphs reach only 60.5%, while GloVe vectors bring knowledge of words from a much larger corpus. Without regularisation the embedding model memorises its training folds. With regularisation the gap between training and test accuracy falls from 23 points to 13, and test accuracy does not drop.

In one pass of out-of-fold predictions the regularised model gets 39 of 50 clear paragraphs and 39 of 50 unclear paragraphs right, so its errors are balanced between the two classes.

**Check against the client's labels.** Trained on all 100 rule-labelled paragraphs, the regularised model agrees with the client on 5 of the 9 paragraphs the client labelled. That is the same score as the rule itself, and the same as always answering "clear".

### 5d. Task 2 conclusions

| Criterion | Result |
| --- | --- |
| Better than guessing the majority class | Yes on the rule's labels: 77.9% against 50.0%. Not shown on the client's labels: 5 of 9 |
| Does not overfit on the training data | Partly: 91.0% on training folds against 77.9% on test folds |
| Uses a more advanced technique | Yes: pre-trained GloVe word embeddings |

The prototype shows that a small model with pre-trained embeddings can learn the labels it is given from only 100 examples. It does not show that the model detects clarity, because the labels came from a rule that disagrees with the client's own judgement almost half the time.

**Top suggestion for improvement.** Collect real labels before developing the model further. A few hundred paragraphs, each read by two people who follow a short written definition of "clear enough", would give labels that measure what the client cares about and a way to see how often people themselves disagree. Until then the model should only flag text for a human moderator.

## 6. Self-reflection

The feature selection process in the model-building phase could be refined. Specifically, incorporating feature importance analysis might enhance model accuracy by identifying and focusing on the most predictive features. To implement this improvement, further study on feature selection techniques and more experimentation time would be beneficial.

## 7. References

1. AssemblyAI (2022) *How to evaluate ML models | Evaluation metrics for machine learning*. https://www.youtube.com/watch?v=LbX4X71-TFI (Accessed: 1 March 2024).
2. Brownlee, J. (2021) *SMOTE for imbalanced classification with Python*. https://machinelearningmastery.com/smote-oversampling-for-imbalanced-classification/ (Accessed: 1 March 2024).
3. GeeksforGeeks (2024) *Word Embedding using Word2Vec*. https://www.geeksforgeeks.org/python-word-embedding-using-word2vec/
4. IBM Technology (2021) *What are Convolutional Neural Networks (CNNs)?* https://www.youtube.com/watch?v=QzY57FaENXg
5. OpenAI (2024) *ChatGPT (3.5)* [Large language model]. https://chat.openai.com
6. scikit-learn (2022) *LabelEncoder*. https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.LabelEncoder.html
7. Hugging Face (no date) *sentence-transformers/all-MiniLM-L6-v2*. https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2
8. Keras Team (2023) *Keras documentation: The Functional API*. https://keras.io/guides/functional_api/
9. Pennington, J., Socher, R. and Manning, C. D. (2014) 'GloVe: Global Vectors for Word Representation', *Proceedings of EMNLP 2014*, pp. 1532-1543. Added for the December 2026 re-test.

## Revision note (December 2026)

The submitted report described the approach in general terms and gave no results. Checking it against the notebook showed several statements that the code and its saved output do not support. They were changed as follows.

- **Results added.** All figures in Sections 2, 4 and 5 come from the output saved in `code_comp1804.ipynb`, or from `task2_revisited_results.txt` for the re-test. The baseline in Section 4b is computed from the test set's topic counts.
- **Executive summary.** It said the clarity model was an SVM and that both models were successful. The clarity model was a neural network and it did not learn.
- **Sections 1 and 2.** The report said philosophy was the under-represented topic, that missing values were filled with the mode, and that outliers were log-transformed. The small topic is movies about artificial intelligence, rows with missing values were removed, and the notebook has no log transformation.
- **Section 4a.** The report said the regularisation strength was tuned and that logistic regression was benchmarked against four other classifiers. The notebook holds no search and no saved results for the other classifiers.
- **Section 4c.** The recommended metric is now the macro-averaged F1-score in particular, with the reason.
- **Section 5b.** The report called the labelling manual and gave the threshold as both 0.35 and 25%. The labels came from a rule in code with a threshold of 0.25. The check against the client's nine labels is new.
- **Sections 5c and 5d.** The report said the neural network beat a majority-class baseline. No baseline was computed and the network's loss shows it was guessing. These sections now describe that result and the re-test.
- **Clarity values in the completed dataset.** The `text_clarity` values for unlabelled rows in `Solutions/completed_dataset.csv` came from the submitted prototype. They should be treated as placeholders.

The ethical discussion in Section 5a keeps the submitted points in shorter wording, with one added sentence: the editor's gender was not used as a model input. Section 6 is unchanged.
