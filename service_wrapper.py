"""Semantic Kernel service wrapper.

Responsibilities
----------------
* create the Kernel and register every plugin
* run a single function by name
* run a *function chain*: the output of step N becomes the ``data`` input of step N+1
* validate chain names / inputs, catch errors, log each step, save intermediate outputs
"""
import json
import os
import time
from dataclasses import dataclass, field
from typing import Any

from semantic_kernel import Kernel
from semantic_kernel.functions import KernelArguments

from plugins import AnalysisPlugin, DataPlugin, ReportPlugin

# chain name -> ordered list of (plugin, function)
CHAINS: dict[str, list[tuple[str, str]]] = {
    "full_report": [
        ("DataPlugin", "load_data"),
        ("DataPlugin", "validate_and_clean"),
        ("AnalysisPlugin", "calculate_marks"),
        ("AnalysisPlugin", "assign_grades"),
        ("ReportPlugin", "generate_summary"),
    ],
    "outlier_check": [
        ("DataPlugin", "load_data"),
        ("DataPlugin", "validate_and_clean"),
        ("AnalysisPlugin", "calculate_marks"),
        ("AnalysisPlugin", "detect_outliers"),
        ("ReportPlugin", "generate_summary"),
    ],
}


@dataclass
class StepResult:
    step: int
    plugin: str
    function: str
    seconds: float
    preview: str


@dataclass
class ChainResult:
    chain: str
    success: bool
    final_output: str = ""
    error: str = ""
    steps: list[StepResult] = field(default_factory=list)


class SemanticKernelService:
    def __init__(self, output_dir: str = "outputs", verbose: bool = True) -> None:
        self.kernel = Kernel()
        self.output_dir = output_dir
        self.verbose = verbose
        os.makedirs(output_dir, exist_ok=True)

        self.data_plugin = DataPlugin()
        self.kernel.add_plugin(self.data_plugin, plugin_name="DataPlugin")
        self.kernel.add_plugin(AnalysisPlugin(), plugin_name="AnalysisPlugin")
        self.kernel.add_plugin(ReportPlugin(), plugin_name="ReportPlugin")

    # ------------------------------------------------------------------ utils
    def _log(self, message: str) -> None:
        if self.verbose:
            print(message)

    @staticmethod
    def _preview(value: str, limit: int = 110) -> str:
        text = str(value).replace("\n", " ")
        return text if len(text) <= limit else text[:limit] + "..."

    def list_functions(self) -> dict[str, list[str]]:
        return {name: list(plugin.functions.keys()) for name, plugin in self.kernel.plugins.items()}

    # ---------------------------------------------------------- single function
    async def run_function(self, plugin: str, function: str, **kwargs: Any) -> str:
        """Execute one registered function through the kernel."""
        if plugin not in self.kernel.plugins:
            raise ValueError(f"Unknown plugin '{plugin}'. Available: {list(self.kernel.plugins)}")
        if function not in self.kernel.plugins[plugin].functions:
            raise ValueError(f"Unknown function '{function}' in {plugin}.")
        result = await self.kernel.invoke(plugin_name=plugin, function_name=function, arguments=KernelArguments(**kwargs))
        return str(result.value)

    # -------------------------------------------------------------------- chain
    async def run_chain(self, chain_name: str, input_path: str, save: bool = True) -> ChainResult:
        """Run a named chain; each step's output feeds the next step."""
        result = ChainResult(chain=chain_name, success=False)

        if chain_name not in CHAINS:
            result.error = f"Unknown chain '{chain_name}'. Available: {list(CHAINS)}"
            self._log(f"[ERROR] {result.error}")
            return result
        if not input_path:
            result.error = "An input file path is required."
            self._log(f"[ERROR] {result.error}")
            return result

        steps = CHAINS[chain_name]
        self._log(f"\n=== Running chain '{chain_name}' ({len(steps)} steps) on {input_path} ===")
        current: str = ""
        try:
            for i, (plugin, function) in enumerate(steps, start=1):
                start = time.perf_counter()
                # first step receives the file path, later steps receive previous output
                kwargs = {"path": input_path} if i == 1 else {"data": current}
                current = await self.run_function(plugin, function, **kwargs)
                elapsed = time.perf_counter() - start

                step = StepResult(i, plugin, function, round(elapsed, 4), self._preview(current))
                result.steps.append(step)
                self._log(f"[Step {i}/{len(steps)}] {plugin}.{function}  ({step.seconds}s)\n    -> {step.preview}")

                if save and function != "generate_summary":
                    self._save_intermediate(chain_name, i, function, current)

            result.final_output = current
            result.success = True
            if save:
                self._save_final(chain_name, current)
        except Exception as exc:  # SK wraps errors in FunctionExecutionException
            cause = exc.__cause__ or exc
            result.error = f"{type(cause).__name__}: {cause}"
            self._log(f"[ERROR] Chain '{chain_name}' failed at step {len(result.steps) + 1}: {result.error}")
        return result

    # ------------------------------------------------------------------ saving
    def cleaning_log(self) -> list[str]:
        return list(self.data_plugin.cleaning_log)

    def _save_intermediate(self, chain: str, index: int, function: str, payload: str) -> None:
        path = os.path.join(self.output_dir, f"{chain}_step{index}_{function}.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(payload)

    def _save_final(self, chain: str, report: str) -> None:
        with open(os.path.join(self.output_dir, f"{chain}_report.txt"), "w", encoding="utf-8") as f:
            f.write(report)
        with open(os.path.join(self.output_dir, f"{chain}_cleaning_log.json"), "w", encoding="utf-8") as f:
            json.dump(self.cleaning_log(), f, indent=2)
