"""EnergyIQ. Run from the project folder with python energy.py."""
import json
from pathlib import Path
from urllib.request import urlretrieve
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from sklearn.metrics import silhouette_score, precision_recall_fscore_support
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

SOURCE = "https://archive.ics.uci.edu/static/public/235/individual+household+electric+power+consumption.zip"
METERS = ["kitchen", "laundry", "water_ac"]
PROFILE = ["kwh"] + METERS
SIGNALS = ["kwh", "change", "mean24", "std24", "excess"]
SEED = 42


def load_hours(path=Path("data/uci.zip")):
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        temporary = path.with_suffix(".part")
        urlretrieve(SOURCE, temporary)
        temporary.replace(path)

    raw = pd.read_csv(path, sep=";", na_values=["?"], compression="zip")
    raw.index = pd.to_datetime(raw.Date + " " + raw.Time, format="%d/%m/%Y %H:%M:%S")
    audit = {"minutes": len(raw), "duplicate_minutes": int(raw.index.duplicated().sum())}
    raw = raw.loc[~raw.index.duplicated()].sort_index()

    # One minute at 1 kW consumes 1/60 kWh. Sub-meters already record Wh.
    minute = raw[["Sub_metering_1", "Sub_metering_2", "Sub_metering_3"]] / 1000
    minute.columns = METERS
    minute["kwh"] = raw.Global_active_power / 60
    audit["missing_minutes"] = int(minute.isna().any(axis=1).sum())
    # Keep empty hours on the timeline so rolling windows cannot jump gaps.
    hours = minute.resample("h").sum(min_count=60)
    audit["calendar_hours"] = len(hours)
    audit["complete_hours"] = len(hours.dropna())
    return hours, audit


def features(hours):
    data = hours.copy()
    past = data.kwh.shift(1).rolling(24)
    data["mean24"] = past.mean()
    data["std24"] = past.std()
    data["change"] = data.kwh.diff()
    data["excess"] = data.kwh - data.mean24
    data["hour"] = data.index.hour
    data["weekend"] = data.index.dayofweek >= 5
    return data.dropna().copy()


def cluster(train, data):
    # Scaling prevents the largest numerical feature from dominating distances.
    scaler = StandardScaler().fit(train[PROFILE])
    x = scaler.transform(train[PROFILE])
    trials = []
    for k in range(2, 7):
        model = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(x)
        score = silhouette_score(x, model.labels_, sample_size=3000, random_state=SEED)
        trials.append({"k": k, "inertia": model.inertia_, "silhouette": score})
    table = pd.DataFrame(trials)
    best = int(table.loc[table.silhouette.idxmax(), "k"])
    model = KMeans(n_clusters=best, n_init=10, random_state=SEED).fit(x)
    # Number profiles in order of increasing average energy.
    order = model.cluster_centers_[:, 0].argsort()
    labels = model.predict(scaler.transform(data[PROFILE]))
    return order.argsort()[labels] + 1, table


def evaluate(hours, test, forest, threshold):
    # Perturb a COPY. Recalculate subsequent rolling features too.
    rng = np.random.default_rng(SEED)
    positions = rng.choice(len(test), size=len(test)//50, replace=False)
    injected = test.index[positions]
    altered = hours.copy()
    altered.loc[injected, "kwh"] += rng.uniform(2, 5, len(injected))
    case = features(altered).loc[test.index]
    truth = case.index.isin(injected)
    predictions = {
        "Isolation Forest": forest.predict(case[SIGNALS]) == -1,
        "Train 99th percentile": case.kwh > threshold,
    }
    results = []
    for name, flags in predictions.items():
        p, r, f, _ = precision_recall_fscore_support(
            truth, flags, average="binary", zero_division=0)
        results.append(dict(method=name, injected=len(injected),
                            caught=int((truth & flags).sum()), flagged=int(flags.sum()),
                            precision=p, recall=r, f1=f))
    return pd.DataFrame(results)


@threadpool_limits.wrap(limits=1)
def run():
    out = Path("results")
    out.mkdir(exist_ok=True)
    hours, audit = load_hours()
    data = features(hours)
    cut = int(0.8 * len(data))
    train, test = data.iloc[:cut], data.iloc[cut:]
    data["split"] = np.where(data.index < test.index[0], "train", "test")
    data["profile"], trials = cluster(train, data)

    # 1% is a chosen review budget on training data, not a known fault rate.
    forest = IsolationForest(n_estimators=150, contamination=0.01, random_state=SEED)
    forest.fit(train[SIGNALS])
    data["score"] = -forest.decision_function(data[SIGNALS])
    data["flag"] = (data.score > 0).astype(int)
    benchmark = evaluate(hours, test, forest, train.kwh.quantile(.99))
    audit.update(modeled_hours=len(data), train=len(train), test=len(test),
                 flags=int(data.flag.sum()), first_test=str(test.index[0]))
    data.to_csv(out/"hourly.csv", index_label="ts", float_format="%.9f")
    trials.to_csv(out/"clusters.csv", index=False)
    benchmark.to_csv(out/"benchmark.csv", index=False)
    (out/"audit.json").write_text(json.dumps(audit, indent=2))
    print(audit)
    print(trials, benchmark, sep="\n")


if __name__ == "__main__":
    run()
