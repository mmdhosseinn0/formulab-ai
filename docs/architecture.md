# Phase 1 architecture

```mermaid
flowchart LR
  UI[Streamlit dashboard, ingredient library, designer] --> Core[Pure Python engineering core]
  UI --> Store[SQLAlchemy repository]
  UI --> IO[CSV / XLSX validation and exchange]
  IO --> Core
  Store --> Core
  Store --> DB[(SQLite)]
```

The core defines immutable validated ingredient and recipe objects. The Streamlit app only collects inputs and presents results. The designer evaluates a single manually specified 100% blend; it does not search for a blend or infer any measured property.

Data model:
- `ingredients`: stable text ID, name, category, wet-basis proximate composition and carbohydrate method, price per kg, supplier, lot, source, date, usage interval, notes and demo flag.
- `formulations`: immutable saved revisions with a UUID, name, UTC timestamp, product, revision number, batch size, target ranges and source. Revisions are unique per name within the single MVP product.
- `formulation_items`: child rows capturing the original ingredient ID and full ingredient snapshot (including composition, price and provenance), entered percentage, local bounds, lock reference and the bound/lock source. A snapshot deliberately has no foreign key to the live ingredient catalog: a saved recipe survives catalog edits/deletions. Opening a revision uses those original inputs, not the current specs.
- `workspace_meta`: records successful one-time catalog initialization so intentionally deleted demo materials do not reappear. SQLAlchemy isolates the database layer; migrations and other databases are not part of this release.

Dependencies: Python 3.11+; Streamlit for widgets and tests, Plotly for charts, Pandas for table presentation (also a Streamlit dependency), SQLAlchemy 2 for persistence, OpenPyXL for spreadsheet round trips, defusedxml for safe XML parsing, Pytest for verification. CSV, numerical accumulation, IDs and dates use the standard library. No model, solver or agent dependencies.
