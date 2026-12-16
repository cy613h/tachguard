import pandas as pd

df = pd.read_csv("ml_data/raw.csv")
cols = {c.lower(): c for c in df.columns}

if "type" in cols:
    # Kaggle Malicious URLs dataset: benign / phishing / malware / defacement
    t = df[cols["type"]].str.lower()
    keep = t.isin(["benign", "phishing", "malware"])
    df, t = df[keep], t[keep]
    out = pd.DataFrame({"url": df[cols["url"]], "label": (t != "benign").astype(int)})
elif "label" in cols:
    # UCI PhiUSIIL dataset: 1 = legitimate, 0 = phishing, so flip it
    out = pd.DataFrame({"url": df[cols["url"]], "label": 1 - df[cols["label"]].astype(int)})
else:
    raise SystemExit("Could not find a 'type' or 'label' column. Columns: " + str(list(df.columns)))

out = out.drop_duplicates("url")
n = min(out["label"].value_counts().min(), 50000)
out = out.groupby("label").sample(n=n, random_state=42)
out.to_csv("ml_data/urls.csv", index=False)
print(out["label"].value_counts())