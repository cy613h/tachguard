import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

df = pd.read_csv("ml_data/email_raw/phishing_email.csv").dropna(subset=["text_combined", "label"])
df = df.drop_duplicates("text_combined")
df["text"] = df["text_combined"].astype(str).str[:5000]
df["label"] = df["label"].astype(int)
print(df["label"].value_counts())

X_train, X_test, y_train, y_test = train_test_split(
    df["text"], df["label"], test_size=0.2, random_state=42, stratify=df["label"]
)

model = make_pipeline(
    TfidfVectorizer(min_df=5, max_features=50000, sublinear_tf=True),
    LogisticRegression(max_iter=1000, class_weight="balanced"),
)
model.fit(X_train, y_train)

print(classification_report(y_test, model.predict(X_test), target_names=["safe", "phishing/spam"]))
joblib.dump(model, "guard/analysis/email_text_model.joblib")
print("Saved guard/analysis/email_text_model.joblib")
