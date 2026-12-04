# Learning Reflection – Lab 04

**Kunal – 24215215**

### 1. Why did you select this particular application?
I chose automated student performance analysis because I understand the data well and it naturally breaks into stages (load → clean → calculate → grade → report). Real marks data is also messy, so it was a good way to test validation and error handling instead of just using a perfect dataset. I made the dataset deliberately dirty so every cleaning step has something real to fix.

### 2. What is the role of Semantic Kernel in your application?
Semantic Kernel is the orchestration layer. My Python functions are registered as plugins with `@kernel_function`, so they become named, described, discoverable skills inside a `Kernel`. The service wrapper then calls them with `kernel.invoke(plugin_name, function_name, arguments)` rather than importing and calling them directly. This means functions can be reused, reordered and later handed to an LLM planner without rewriting them.

### 3. What functions did you develop, and how are they connected?
Six functions in three plugins: `load_data` and `validate_and_clean` (DataPlugin); `calculate_marks`, `assign_grades` and `detect_outliers` (AnalysisPlugin); and `generate_summary` (ReportPlugin). They are connected through JSON: each function receives the previous function's JSON output in its `data` argument and returns JSON (the last one returns a text report). Two chains reuse the same first three functions and then diverge – `assign_grades` for the full report and `detect_outliers` for the outlier check.

### 4. How does the service wrapper manage function execution?
`SemanticKernelService` creates the kernel and registers the plugins. For a chain it looks up the ordered list of steps, gives the file path to step 1, feeds each output to the next step, times and prints every step, and saves intermediate results to `outputs/`. It checks plugin/function/chain names and the input path first, and it catches errors, unwraps Semantic Kernel's wrapper exception to show the real cause, and returns a result object so the program never crashes half-way.

### 5. How does function chaining improve data processing and automation?
Chaining removes the manual copy-and-paste between steps, makes the process repeatable (same input gives the same output), and stops immediately at the failing step with a clear message. Because every step is small and independent, I can test it alone, and I can build a new workflow just by changing the list of steps. Running everything with one command is also much faster than calling five functions manually.

### 6. What challenges did you encounter, and how did you resolve them?
- **Passing DataFrames between functions:** Semantic Kernel functions work with strings, so I serialised to JSON records and wrote shared helpers in `plugins/common.py`.
- **Confusing error messages:** Semantic Kernel wraps my exceptions, so the wrapper reads `exc.__cause__` to display the original `DataValidationError`.
- **Mixed-type columns:** a text value like "absent" made the column non-numeric, so cleaning uses `pd.to_numeric(errors="coerce")` first and imputes afterwards.
- **Trusting my own output:** I hand-checked one student's average (87.8) and wrote tests so later changes can't silently break results.

### 7. How would you extend your application to solve a more complex data science problem?
I would add a machine-learning step (e.g. predicting which students are at risk of failing from marks and attendance) as another plugin in the chain, use a local LLM through Ollama to write the narrative report, let a Semantic Kernel planner choose the chain from a plain-English request, store results in a database, and expose the wrapper through the FastAPI service from Lab 3.
