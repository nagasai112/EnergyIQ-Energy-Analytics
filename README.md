# EnergyIQ | Household electricity analytics

Which hours deserve a closer look? EnergyIQ groups hours by appliance use, flags unusual changes and compares the detector with a simple high-usage rule. The project covers one household in Sceaux, France, from December 2006 to November 2010.

**Start with EnergyIQ.ipynb.** Read its saved outputs in VS Code. Then open the dashboard and investigate one flag. The archive contains the original dataset and precomputed results, so you can explore before retraining.

## Run on Windows

Extract the ZIP, open the folder containing this README in VS Code and open a PowerShell terminal. Use Python 3.12.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local address printed in the terminal. Stop the server with Ctrl+C. To run the notebook, install the VS Code Python and Jupyter extensions and select the .venv kernel. On macOS or Linux use python3.12 to create the environment and .venv/bin/python for the other commands.

## Reproduce the results

```powershell
.\.venv\Scripts\python.exe energy.py
.\.venv\Scripts\python.exe test_energy.py
.\.venv\Scripts\python.exe test_app.py
```

The first command rewrites the four files in results. The script downloads data/uci.zip from UCI if absent. The original ZIP is bundled for offline training and excluded from Git by default. The notebook contains the same functions for learning. Edit energy.py to change the dashboard results, rerun it and refresh the app. The reference run used Python 3.12, NumPy 2.3.5, pandas 2.2.3 and scikit-learn 1.8.0. Other versions can produce small differences.

## What the data shows

- Among modeled hours, 20:00 had the highest mean usage at 1.89 kWh. This suggests when to investigate. It does not establish avoidable waste.
- Of 2,075,259 minutes, 25,979 had missing energy readings. Requiring full hours retained 34,085 of 34,589 hourly bins. Requiring a complete prior day left 32,449 rows. Totals describe covered hours only.
- The first 25,959 hours trained the models. The final 6,490 tested detection. The first test hour began on 7 February 2010 at 22:00. Test history can use earlier observed readings.
- K-Means selected five profiles from k = 2 through 6. Sampled silhouette was 0.625 on 3,000 training rows. Water heating and AC share one meter. Total usage includes unmetered loads too.
- Isolation Forest marked 273 original hours for review across both splits. No confirmed fault labels exist. These flags do not prove energy waste.

### Controlled spike experiment

On a separate copy of the test period, 129 seeded injections added 2–5 kWh each. We recomputed rolling features after injection. Both methods were calibrated on original training data using approximately a 1% review budget.

| Method | Hits | Other flags | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| Isolation Forest | 98 | 19 | 83.76% | 75.97% | 79.67% |
| Training 99th percentile | 81 | 11 | 88.04% | 62.79% | 73.30% |

The model found 17 extra spikes at the cost of eight extra flags on untouched hours. The simpler rule had higher precision. The test labels describe injections only. Real faults, drops and slow changes require separate validation. Repeating the experiment across seeds and spike sizes would check robustness.

## MySQL 8 exercise

With a local MySQL 8 server running, use an account allowed to create a dedicated energyiq database and tables. The loader prompts for credentials. Never put passwords in Git.

```powershell
.\.venv\Scripts\python.exe load_mysql.py
```

The loader applies sql/schema.sql, then imports results/hourly.csv into readings and predictions, linked by timestamp. Only modeled hours enter SQL. Repeat imports update matching timestamps. Use a fresh database if changing the date coverage because earlier rows are retained. Open sql/analysis.sql in MySQL Workbench and run each numbered query. Query 1 should return hour 20 first. Query 4 should cover 6,490 test hours. The Python dashboard reads the CSV directly.

## Learn it in four sessions

1. **Pandas and EDA** — work through notebook sections 1–4. Explain how a missing minute affects the next day's features.
2. **SQL** — run queries 1–7. Compare RANK with DENSE_RANK using the same rounded totals. Explain why query 5 filters after computing neighbors.
3. **ML** — work through sections 5–8. Try smaller spikes, record precision and recall, and explain which method you would use with a limited review team.
4. **Presentation** — open the dashboard, filter to Test and export the flags. Use the meter readings and preceding hour to describe one case. Avoid assigning a cause without evidence.

## CV wording after reproducing the work

- Processed 2.07M minute readings into 32,449 hourly samples and analyzed usage with MySQL CTEs and window functions.
- Identified five household energy profiles using K-Means and achieved a sampled training silhouette score of 0.625.
- Detected 98 of 129 synthetic test spikes with Isolation Forest, improving recall by 13.18 percentage points over a percentile rule.
- Built a Streamlit dashboard with Plotly to investigate flagged hours, compare usage profiles and export filtered records.

## Data attribution

Hebrail, G. & Berard, A. (2006). [Individual Household Electric Power Consumption](https://doi.org/10.24432/C58K54). UCI Machine Learning Repository. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The bundled source archive is unchanged. Derived files aggregate, filter and enrich readings with features and model outputs.
