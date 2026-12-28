"""Quick checks on saved results and the direction of rolling windows."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from energy import features

sample = pd.DataFrame({"kwh": range(50)}, index=pd.date_range("2020", periods=50, freq="h"))
built = features(sample)
assert built.iloc[0].mean24 == 11.5
sample.iloc[24] = np.nan
assert features(sample).index.tolist() == [sample.index[49]]

d = pd.read_csv("results/hourly.csv", parse_dates=["ts"])
audit = json.loads(Path("results/audit.json").read_text())
assert len(d) == audit["modeled_hours"] and d.ts.is_unique
assert d.ts.is_monotonic_increasing and not d.isna().any().any()
assert d[d.split=="train"].ts.max() < d[d.split=="test"].ts.min()
assert d.flag.sum() == audit["flags"]
scores = pd.read_csv("results/benchmark.csv")
assert np.allclose(scores.caught / scores.injected, scores.recall)
assert np.allclose(scores.caught / scores.flagged, scores.precision)
assert np.allclose(2*scores.caught / (scores.flagged+scores.injected), scores.f1)
print("Data checks passed")
