# Phase 1 verification record

The independent hand calculation and expected results are recorded in [engineering methodology](engineering_methodology.md). The automated suite exercises the same independent fixture, range checks, lock violations, tolerance boundaries, dependency-backed SQLite persistence, CSV/XLSX round trips, and navigation through a saved formulation in Streamlit. These fixtures test software behavior, not industrial accuracy.

Run `python -m pip install -r requirements-dev.txt` followed by `python -m pytest -q` from the project root to obtain a test result. The Docker build also executes this suite before creating the runtime image.


## Manual review and execution status

The shipped reference draft is 900 kg of Milk, 80 kg of WPC and 20 kg of Skim Milk Powder. Hand-calculated expectations: 1,000 kg total; 100.0 kg protein (10.00%); 22.2 kg fat (2.22%); 194.2 kg solids (19.42%); 80.58% moisture; 1,217 CU total (1.217 CU/kg). All prices and compositions in this reference are DEMO DATA.

Preview publication stopped on a connection error before returning a build or test result. The manual checks above are expected values, not evidence of a passing automated run.
