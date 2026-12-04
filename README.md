# Lab 04 – Semantic Kernel Service Wrapper with Function Chains

**Student:** Kunal  
**Register Number:** 24215215  
**Programme:** B.Sc. Data Science – Third Year  
**Stack:** Python · Microsoft Semantic Kernel · Pandas · VS Code · GitHub (100 % free, no API keys)

---

## 1. Problem Statement and Objectives

Analysing student marks by hand is repetitive: load the file, repair bad entries, compute averages, assign grades, write a report. This project automates the whole job as a **Semantic Kernel function chain** where every step is a reusable native Python function registered as a plugin, and a **service wrapper** coordinates execution.

**Objectives**

- Initialise a Semantic Kernel instance and register native functions as plugins with `@kernel_function`.
- Build a service wrapper that runs single functions or complete chains.
- Pass the output of one function as the input of the next.
- Add input validation, error handling, intermediate outputs and tests.
- Keep the whole project modular, documented and reproducible on GitHub.

## 2. Dataset Description

| File | Purpose |
|---|---|
| `data/students.csv` | 41 synthetic student records, **deliberately dirty** (missing marks, `"absent"` text, marks of 105, attendance of −5, a duplicate ID, a nameless row, an all-empty row, plus two extreme students) |
| `data/students_small.csv` | 5 clean records for quick manual checking |
| `data/bad_columns.csv`, `data/empty.csv` | Invalid files used for error-handling tests |

Columns: `student_id, name, math, science, english, history, computer_science, attendance`.  
The data is synthetic (generated with a fixed random seed) – no confidential data is used.

## 3. Installation and Execution

```bash
git clone https://github.com/<your-username>/Lab04-SemanticKernel-FunctionChains.git
cd Lab04-SemanticKernel-FunctionChains
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python main.py --list                                    # show plugins, functions, chains
python main.py                                           # run both chains on data/students.csv
python main.py --chain full_report --input data/students_small.csv
python main.py --function DataPlugin.load_data --input data/students_small.csv   # one function alone
python -m unittest discover -s tests -v                  # 15 tests
```

## 4. Repository Structure

```
├── main.py                 # CLI entry point (chains, single functions, --list)
├── service_wrapper.py      # SemanticKernelService: kernel setup + chain execution
├── plugins/
│   ├── common.py           # shared constants, JSON <-> DataFrame helpers
│   ├── data_plugin.py      # load_data, validate_and_clean
│   ├── analysis_plugin.py  # calculate_marks, assign_grades, detect_outliers
│   └── report_plugin.py    # generate_summary
├── data/                   # sample inputs
├── outputs/                # intermediate + final results of real runs
├── screenshots/            # execution & test screenshots
├── tests/test_workflow.py  # unit / chain / error-handling tests
├── requirements.txt
├── .gitignore
├── README.md
└── reflection.md
```

## 5. Individual Functions

| Plugin | Function | What it does |
|---|---|---|
| `DataPlugin` | `load_data(path)` | Validates the path (exists, `.csv`, non-empty, required columns) and returns the data as JSON records |
| `DataPlugin` | `validate_and_clean(data)` | Converts text to numbers, nulls marks outside 0–100, drops duplicate IDs / nameless / all-empty rows, fills remaining gaps with the **subject median**, and logs every action |
| `AnalysisPlugin` | `calculate_marks(data)` | Adds `total`, `average` and class `rank` |
| `AnalysisPlugin` | `assign_grades(data)` | Adds `category` (Distinction ≥85, First Class ≥70, Second Class ≥55, Pass ≥40, Fail) and `attendance_risk` (<75 %) |
| `AnalysisPlugin` | `detect_outliers(data)` | Flags students whose average falls outside the IQR fences (Q1 − 1.5·IQR, Q3 + 1.5·IQR) |
| `ReportPlugin` | `generate_summary(data)` | Produces a text report: class stats, subject averages, category counts, top 3, attendance risks, outliers |

Because Semantic Kernel functions exchange strings, DataFrames travel between steps as JSON records.

## 6. Function Chain Architecture

```mermaid
flowchart LR
    A[CSV file] --> B[load_data]
    B -->|JSON| C[validate_and_clean]
    C -->|JSON| D[calculate_marks]
    D -->|JSON| E{chain}
    E -->|full_report| F[assign_grades]
    E -->|outlier_check| G[detect_outliers]
    F -->|JSON| H[generate_summary]
    G -->|JSON| H
    H --> I[Report + saved outputs]
```

| Chain | Steps |
|---|---|
| `full_report` | load_data → validate_and_clean → calculate_marks → assign_grades → generate_summary |
| `outlier_check` | load_data → validate_and_clean → calculate_marks → detect_outliers → generate_summary |

Each chain has **five sequential functions** (requirement: at least three). Step 1 receives the file path; every later step receives the previous step's output as its `data` argument.

## 7. Service Wrapper Functionality (`service_wrapper.py`)

`SemanticKernelService`:

1. Creates the `Kernel` and registers `DataPlugin`, `AnalysisPlugin`, `ReportPlugin` with `kernel.add_plugin(...)`.
2. `list_functions()` – lists everything registered.
3. `run_function(plugin, function, **kwargs)` – validates names, then calls `kernel.invoke(...)`.
4. `run_chain(chain_name, input_path)` – looks up the chain in `CHAINS`, executes steps in order, pipes outputs forward, times and prints each step, and saves intermediate JSON files to `outputs/`.
5. Catches errors (including Semantic Kernel's wrapped `FunctionExecutionException`), unwraps the real cause, and returns a `ChainResult(success, error, steps, final_output)` instead of crashing.

## 8. Sample Input and Output

Command: `python main.py --chain full_report --input data/students.csv`

```
=== Running chain 'full_report' (5 steps) on data/students.csv ===
[Step 1/5] DataPlugin.load_data  ...
[Step 2/5] DataPlugin.validate_and_clean  ...
[Step 3/5] AnalysisPlugin.calculate_marks  ...
[Step 4/5] AnalysisPlugin.assign_grades  ...
[Step 5/5] ReportPlugin.generate_summary  ...

--- Cleaning log ---
  * Rows received: 41
  * Non-numeric values in 'math' converted to missing: 1
  * Out-of-range values in 'computer_science' set to missing: 1
  * Out-of-range values in 'attendance' set to missing: 1
  * Duplicate student_id rows removed: 1
  * Rows without a name removed: 1
  * Rows with no marks at all removed: 1
  * Rows after cleaning: 38

STUDENT PERFORMANCE REPORT
Students analysed : 38
Class average     : 69.63
Pass rate         : 97.4%
Strongest subject: science | Weakest subject: computer_science
Distinction: 7 | First Class: 11 | Second Class: 16 | Pass: 3 | Fail: 1
Top student: Topper X (99.80)
```

Full logs of real runs are in [`outputs/`](outputs/) (`sample_run.txt`, per-step JSON files, reports and cleaning logs).

## 9. Testing Results

`python -m unittest discover -s tests -v` → **15 tests, all passing** (`outputs/test_results.txt`).

| Area | Tests |
|---|---|
| Individual functions | load returns records; average = 87.8 for a hand-checked student; grade categories correct |
| Complete chains | clean data (5 students); dirty data (41 → 38 rows); outlier chain flags *Struggler Y*; intermediate files saved |
| Error handling | missing file, wrong extension, missing columns, empty CSV, unknown chain, empty path, invalid JSON between steps, unknown function |

**Manual vs. chain execution:** calling the five functions by hand needs copy-pasting each JSON output into the next call and is easy to get wrong; the chain does it in one command, logs every step, saves intermediates and stops cleanly on the first error.

## 10. Learning Outcomes and Limitations

- Learned how Semantic Kernel plugins, `@kernel_function` and `kernel.invoke` turn ordinary Python into orchestrated, reusable skills.
- Learned to design functions with a single responsibility so they can be re-ordered into different chains (`assign_grades` ↔ `detect_outliers`).
- Learned defensive design: validate inputs in every step and report failures instead of crashing.

**Limitations / future work:** JSON strings are simple but slow for big data; median imputation is basic; chains are fixed lists. Possible extensions: a local LLM via Ollama to write the narrative summary, a planner that picks the chain automatically, and exposing `run_chain` through the Lab 3 FastAPI service.

## 11. Suggested Commit History

1. `Initial project setup: structure, requirements, .gitignore, sample data`
2. `Add data, analysis and report plugins`
3. `Add service wrapper, CLI and function chains`
4. `Add unit tests, error handling and sample outputs`
5. `Add README, reflection and screenshots`
