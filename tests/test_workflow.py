"""Run with:  python -m unittest discover -s tests -v   (from the repo root)"""
import asyncio
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from service_wrapper import CHAINS, SemanticKernelService  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def run(coro):
    return asyncio.run(coro)


class IndividualFunctionTests(unittest.TestCase):
    def setUp(self):
        self.svc = SemanticKernelService(output_dir=tempfile.mkdtemp(), verbose=False)

    def test_load_data_returns_json_records(self):
        out = run(self.svc.run_function("DataPlugin", "load_data", path=f"{DATA}/students_small.csv"))
        self.assertEqual(len(json.loads(out)), 5)

    def test_calculate_marks_adds_average_and_rank(self):
        raw = run(self.svc.run_function("DataPlugin", "load_data", path=f"{DATA}/students_small.csv"))
        out = json.loads(run(self.svc.run_function("AnalysisPlugin", "calculate_marks", data=raw)))
        self.assertEqual(out[0]["average"], 87.8)  # (88+92+85+79+95)/5
        self.assertEqual(out[0]["rank"], 1)

    def test_grade_categories(self):
        raw = run(self.svc.run_function("DataPlugin", "load_data", path=f"{DATA}/students_small.csv"))
        marks = run(self.svc.run_function("AnalysisPlugin", "calculate_marks", data=raw))
        graded = json.loads(run(self.svc.run_function("AnalysisPlugin", "assign_grades", data=marks)))
        self.assertEqual([r["category"] for r in graded], ["Distinction", "Second Class", "Pass", "Fail", "First Class"])


class ChainTests(unittest.TestCase):
    def setUp(self):
        self.svc = SemanticKernelService(output_dir=tempfile.mkdtemp(), verbose=False)

    def test_full_chain_on_clean_data(self):
        res = run(self.svc.run_chain("full_report", f"{DATA}/students_small.csv"))
        self.assertTrue(res.success, res.error)
        self.assertEqual(len(res.steps), len(CHAINS["full_report"]))
        self.assertIn("Students analysed : 5", res.final_output)

    def test_chain_cleans_dirty_data(self):
        res = run(self.svc.run_chain("full_report", f"{DATA}/students.csv"))
        self.assertTrue(res.success, res.error)
        self.assertIn("Students analysed : 38", res.final_output)  # 41 raw rows -> 38 valid
        self.assertTrue(any("Duplicate" in l for l in self.svc.cleaning_log()))

    def test_outlier_chain_flags_extreme_students(self):
        res = run(self.svc.run_chain("outlier_check", f"{DATA}/students.csv"))
        self.assertTrue(res.success, res.error)
        self.assertIn("Struggler Y", res.final_output.split("Outliers")[1])

    def test_intermediate_files_saved(self):
        run(self.svc.run_chain("full_report", f"{DATA}/students_small.csv"))
        files = os.listdir(self.svc.output_dir)
        self.assertIn("full_report_report.txt", files)
        self.assertIn("full_report_step3_calculate_marks.json", files)


class ErrorHandlingTests(unittest.TestCase):
    def setUp(self):
        self.svc = SemanticKernelService(output_dir=tempfile.mkdtemp(), verbose=False)

    def _fails(self, chain, path, text):
        res = run(self.svc.run_chain(chain, path))
        self.assertFalse(res.success)
        self.assertIn(text, res.error)

    def test_missing_file(self):
        self._fails("full_report", f"{DATA}/nope.csv", "File not found")

    def test_wrong_extension(self):
        self._fails("full_report", "notes.txt", "Only .csv")

    def test_missing_columns(self):
        self._fails("full_report", f"{DATA}/bad_columns.csv", "Missing required column")

    def test_empty_csv(self):
        self._fails("full_report", f"{DATA}/empty.csv", "no rows")

    def test_unknown_chain(self):
        self._fails("does_not_exist", f"{DATA}/students_small.csv", "Unknown chain")

    def test_empty_path(self):
        self._fails("full_report", "", "required")

    def test_bad_json_between_steps(self):
        with self.assertRaises(Exception):
            run(self.svc.run_function("AnalysisPlugin", "calculate_marks", data="not json"))

    def test_unknown_function(self):
        with self.assertRaises(ValueError):
            run(self.svc.run_function("DataPlugin", "fly"))


if __name__ == "__main__":
    unittest.main()
