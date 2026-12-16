import io
import urllib.request
import zipfile

import pandas as pd

raw = urllib.request.urlopen("https://tranco-list.eu/top-1m.csv.zip").read()
z = zipfile.ZipFile(io.BytesIO(raw))
domains = pd.read_csv(z.open(z.namelist()[0]), header=None, names=["rank", "domain"])["domain"].head(10000)

rows = []
for d in domains:
    rows += [f"https://{d}", f"https://www.{d}", f"http://{d}/"]
safe = pd.DataFrame({"url": rows, "label": 0})

base = pd.read_csv("ml_data/urls_base.csv")
pd.concat([base, safe]).sample(frac=1, random_state=42).to_csv("ml_data/urls.csv", index=False)
print("Done:", len(safe), "safe URLs added")
