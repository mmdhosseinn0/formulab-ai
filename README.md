# FormuLab AI

**Intelligent Formulation. Scientific Optimization. Better Products.**

The Streamlit workspace supports manually designed **High-Protein Yogurt** formulations, a demonstration machine-learning lab, constrained ingredient-cost minimization, a rule-based assistant with an optional per-visitor LLM narrative, factorial and selected response-surface ingredient designs, experiment records, and PDF/Excel exports. The 16-record catalog and simulated dataset are illustrative, not industrial data. Reusable model persistence, calibrated prediction uncertainty, and reports linking model results to formulations are not yet implemented.

## Run locally (Python 3.11+)

From the project root:

```sh
python3 -m venv .venv
source .venv/bin/activate                  # PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open `http://localhost:8501`. On Windows, use `py -3.11 -m venv .venv` if `python3` is unavailable. Industry data is not needed to start. The default database is `data/formulab.sqlite3`; the app creates and seeds it on first launch. Override it with the `FORMULAB_DB_PATH` environment variable. Back up the database for durable records.

## Workflow

1. **Dashboard:** review the reference formula or your latest saved revision and check the calculated composition against its target ranges.
2. **Ingredient Library:** search, filter or compare up to four ingredients. In **Add / edit**, enter a stable ID, composition, carbohydrate method, cost, limits and data source. You can edit or delete records without modifying a previously saved formulation.
3. **Formulation Designer:** start from the illustrative formula, open a saved revision, or create a new draft. Add materials, set inclusion percentages and batch mass, and tighten inherited limits as needed. Lock an inclusion to prevent accidental edits or removal until explicitly unlocked. Record the source of each enabled target and adjust the ingredient constraint sources as needed.
4. Once the percentages close and hard constraints are met, review the per-material mass and ingredient cost, component masses, moisture and target outcomes. **Save formulation revision** creates a new immutable revision; target misses remain visible and do not block saving. Unsaved drafts survive page navigation within the same browser session only. Existing draft rows keep their material snapshots; remove and add an unlocked row to refresh it from the current catalog.
5. **Machine Learning Lab:** compare LASSO, Ridge, Elastic Net, linear, random forest, gradient boosting, SVR and degree-two polynomial ridge on simulated or uploaded data; identify composition columns, process columns, the measured target, and an independent experiment/batch grouping column. Training uses grouped holdout and grouped cross-validation with median imputation and scaling fit only within training folds. The ILR transform requires positive, complete compositions summing to 100%; it rejects zeros instead of guessing their meaning. Save evaluation summaries and export them separately; the predictor itself is not persisted and results do not constitute a validated prediction service.
6. **Optimization Center:** select a saved revision and solve a minimum ingredient-cost linear program using stored material snapshots, bounds, locks and target ranges. Alternatively sample cost/protein trade-offs at protein thresholds. The displayed non-dominated options are sampled, not the complete Pareto front; temporary thresholds are not saved as product targets. A candidate can be saved as another revision. If infeasible, constraints must be reviewed manually; no unique conflict attribution is claimed.
7. **Experiment Manager:** create, edit, delete, and compare entries linked to saved formulations. Add individual numerical measurements with units, method and conditions, and attach files up to 5 MiB each. Export a long-format CSV of measurements and ingredient snapshots for review; it must be filtered and pivoted before ML training, with repeated measurements grouped by experiment or batch. Attachments are stored in the database and should be downloaded only when trusted. Deleting an experiment removes its measurements and attachments. Model predictions are not linked.
8. **Reports & Export:** download a PDF or editable Excel snapshot of a saved formulation, optionally including one linked experiment and its measured results. Neither export includes attachments, model metrics, or optimization history. The built-in PDF font has limited non-Latin support; use Excel for non-Latin text until a suitable embedded font and shaping are supported.
9. **Formulation Assistant:** run a rule-based review of a saved formulation and optionally compute a minimum-cost candidate. Optionally each visitor can submit their own Fireworks API key to generate a separately labeled, unverified narrative. Get an account at https://fireworks.ai. Requests send calculated summary values and targets to Fireworks only after explicit consent; ingredient names, notes and attachments are not sent. The key is passed to the server over the app connection and kept in the visitor's Streamlit session, not saved to the database; use only a trusted HTTPS deployment, and clear the field after use. The app does not have authentication or user isolation, so it is not suitable for confidential data or secrets on a shared deployment. The narrative may be wrong and never replaces engine results or safety review.
10. **Experimental Design:** select one unlocked balancing ingredient and unlocked factors for full factorial, regular half-fraction factorial (3–8 factors), face-centered central composite (2–6 factors), or Box–Behnken (3–6 factors). The half-fraction generator is the product of all other coded factors; effects are aliased (for three factors, main effects with two-factor interactions). Each entire design is rejected if any point fails closure, a bound, a lock or a target. Response-surface plans include user-selected center replicates. The matrix is not automatically saved as experiments or randomized. Upload measured runs as CSV to fit an exploratory quadratic surface, including interaction terms; rank-deficient designs are rejected. Reported metrics are in-sample, not predictive validation.

### CSV and Excel catalog exchange

Download the catalog or empty CSV template from **Import / export**. CSV must be UTF-8; Excel must be a single-sheet `.xlsx` workbook with literal values. Keep the exported headers; `carbohydrate_method` must be `direct` or `by_difference`. Carbohydrate may be blank only for `by_difference`; `demo` accepts `true` or `false`. Use ISO dates, wet-basis percentages and one consistent currency (CU/kg). Enter source details for both composition and cost as applicable. Imports are all-or-nothing; duplicate IDs are errors unless they already exist in the database and updates were explicitly enabled. Demo records cannot be relabeled as user data. Limit: 5 MiB, 2,000 rows.

## Verification

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The suite uses hand-computed balances and checks validation, locks, target decisions, database persistence, both catalog formats and the Streamlit navigation/save/reopen flow. See [engineering methodology](docs/engineering_methodology.md), [architecture and schema](docs/architecture.md), and the [verification record](docs/validation.md).

## Docker

```sh
docker build -t formulab-ai .
docker volume create formulab-data
docker run --rm -p 8080:8080 -v formulab-data:/data formulab-ai
```

Open `http://localhost:8080`. The Docker build gates the runtime image on passing tests. The FreeMilk preview uses the container's temporary storage: records may disappear when it restarts or is republished. Use a persistent volume for durable use. This MVP has no account-level isolation; run it in a trusted workspace and do not enter confidential data in a shared deployment.

**Food-safety and regulatory boundary:** DEMO DATA is fictional, including prices and usage bounds. User-entered data and constraint sources are not independently verified. As-mixed balances do not verify manufacturing yield, food safety, microbiological stability, allergens, shelf life, labeling, or regulatory compliance.


## Automated verification on GitHub

The repository is public at <https://github.com/mmdhosseinn0/formulab-ai>. The `.github/workflows/tests.yml` workflow runs the Python 3.11 test suite on pushes, pull requests, or manual dispatch. The suite passed on commit `86d651f` (job 151156109994) and `1571cf0` (job 151163717319); later commits need their own passing run before they can be described as verified. A workflow file alone is not evidence of a passing run.

## Live deployment

The app is deployed on Streamlit Community Cloud at <https://formulab-ai-6kubktedcjuasbseesdenq.streamlit.app> from this repository (`main`, `app.py`), and its dashboard was opened there after the Python version was changed from the host's default 3.14 to 3.12. Python 3.12 is needed because the host's default interpreter has no prebuilt `pyarrow` wheel; `runtime.txt` records the same interpreter for hosts that read it, and the app's own setting in Streamlit Community Cloud is what took effect. The hosted instance keeps its SQLite database in temporary storage, so records may disappear when it reboots, and it has no user accounts, so do not enter confidential data. The FreeMilk preview upload of this project failed at the network layer repeatedly, so the hosted link comes from Streamlit Community Cloud instead.

## From Epoxy Resin Formulation Optimization to AI-Driven Food Formulation

The portfolio applies regularized regression concepts used in formulation optimization to food mixtures, explicitly addressing compositional closure, grouped evaluation and experimental conditions. Coefficients are predictive associations in transformed coordinates, not evidence of causal effects. The example data are simulated and are not evidence of performance on food products.
