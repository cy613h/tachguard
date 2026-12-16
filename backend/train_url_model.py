import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split

from guard.analysis.url_features import FEATURE_NAMES, extract_features

df = pd.read_csv("ml_data/urls.csv").dropna(subset=["url", "label"])
X = [extract_features(u) for u in df["url"]]
y = df["label"].astype(int)

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

model = RandomForestClassifier(
    n_estimators=200, class_weight="balanced", n_jobs=-1, random_state=42
)
model.fit(X_train, y_train)

print(classification_report(y_test, model.predict(X_test), target_names=["safe", "phishing"]))
for name, score in sorted(zip(FEATURE_NAMES, model.feature_importances_), key=lambda p: -p[1]):
    print(f"{name:20s} {score:.3f}")

joblib.dump(model, "guard/analysis/url_model.joblib")
print("Saved guard/analysis/url_model.joblib")
