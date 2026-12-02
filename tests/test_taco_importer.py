import json
import os
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite://"

from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.importers.taco import (
    DatasetAnalysis,
    analyze_record,
    database_duplicate_ids,
    import_problems,
    main,
    select_imports,
)
from app.models import Problems, TestCases


def _record(**overrides):
    record = {
        "question": (
            "Add two integers.\n"
            "Input Format:\nTwo integers a and b.\n"
            "Output Format:\nTheir sum.\n"
            "Example 1:\nInput:\n2 3\nOutput:\n5\n"
            "Constraints:\n1 <= a, b <= 100\n"
        ),
        "input_output": json.dumps(
            {"inputs": ["2 3\n", "10 20\n"], "outputs": ["5\n", "30\n"]}
        ),
        "difficulty": "EASY",
        "name": "Add two integers",
        "source": "codeforces",
        "tags": "['math']",
        "raw_tags": "[]",
        "skill_types": "[]",
        "url": "https://example.com/problem",
        "starter_code": "",
        "picture_num": "0",
        "time_limit": "2 seconds",
        "memory_limit": "128 megabytes",
    }
    record.update(overrides)
    return record


class TacoAnalyzerTests(unittest.TestCase):
    def test_maps_difficulty_and_keeps_only_public_examples_visible(self):
        result = analyze_record(_record(), 0)

        self.assertTrue(result.compatible)
        self.assertEqual(result.difficulty, "Easy")
        self.assertEqual([case.is_hidden for case in result.problem.test_cases], [False, True])
        self.assertEqual(result.problem.execution_mode, "stdin")
        self.assertEqual(result.problem.memory_limit, 131072)
        self.assertEqual(result.problem.tags[0], "math")

    def test_rejects_function_requirements_and_malformed_test_cases(self):
        function_record = _record(
            input_output=json.dumps(
                {"fn_name": "solve", "inputs": ["2 3"], "outputs": ["5"]}
            )
        )
        function_result = analyze_record(function_record, 1)
        self.assertIn("function-based execution requirement", function_result.rejection_reasons)

        malformed = analyze_record(
            _record(input_output=json.dumps({"inputs": ["2"], "outputs": []})),
            2,
        )
        self.assertFalse(malformed.compatible)
        self.assertTrue(malformed.missing_test_cases)
        self.assertIn("input/output test-case counts differ", malformed.rejection_reasons)

    def test_generates_a_stable_id_when_dataset_name_is_missing(self):
        record = _record(name=None)
        first = analyze_record(record, 1)
        second = analyze_record(record, 99)

        self.assertTrue(first.original_id)
        self.assertEqual(first.original_id, second.original_id)
        self.assertTrue(first.problem.title)
        self.assertIn("title", first.missing_metadata)

    def test_missing_resource_limits_use_safe_defaults_and_are_reported(self):
        result = analyze_record(_record(time_limit=None, memory_limit=None), 3)

        self.assertTrue(result.compatible)
        self.assertEqual(result.problem.time_limit, 2.0)
        self.assertEqual(result.problem.memory_limit, 128000)
        self.assertIn("time_limit", result.missing_metadata)
        self.assertIn("memory_limit", result.missing_metadata)

    def test_sample_input_output_sections_are_marked_public(self):
        record = _record(
            question=(
                "Add two integers.\n"
                "Sample Input:\n2 3\n"
                "Sample Output:\n5\n"
                "Constraints:\n1 <= a, b <= 100\n"
            ),
            input_output=json.dumps({"inputs": ["2 3\n"], "outputs": ["5\n"]}),
        )

        result = analyze_record(record, 4)

        self.assertTrue(result.compatible)
        self.assertFalse(result.problem.test_cases[0].is_hidden)


class TacoImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(cls.engine)
        cls.session_factory = sessionmaker(bind=cls.engine)

    @classmethod
    def tearDownClass(cls):
        Base.metadata.drop_all(cls.engine)
        cls.engine.dispose()

    def setUp(self):
        self.session = self.session_factory()
        self.session.query(TestCases).delete()
        self.session.query(Problems).delete()
        self.session.commit()

    def tearDown(self):
        self.session.close()

    def test_import_is_duplicate_safe_and_persists_test_visibility(self):
        analysis = analyze_record(_record(), 0)
        inserted, skipped = import_problems(self.session, [analysis.problem])
        self.assertEqual((inserted, skipped), (1, 0))

        inserted, skipped = import_problems(self.session, [analysis.problem])
        self.assertEqual((inserted, skipped), (0, 1))
        problem = self.session.query(Problems).one()
        cases = (
            self.session.query(TestCases)
            .filter(TestCases.problem_id == problem.id)
            .order_by(TestCases.id)
            .all()
        )
        self.assertEqual([case.is_hidden for case in cases], [False, True])

    def test_dry_run_detects_existing_ids_without_writing(self):
        first = analyze_record(_record(), 0)
        second = analyze_record(
            _record(url="https://example.com/another-problem"),
            1,
        )
        analysis = DatasetAnalysis(
            dataset_name="test",
            splits={"train": 2},
            columns={"train": []},
            records=[first, second],
        )
        existing = first.problem
        self.session.add(
            Problems(
                title=existing.title,
                description=existing.description,
                difficulty=existing.difficulty,
                constraints=existing.constraints,
                input_format=existing.input_format,
                output_format=existing.output_format,
                source="taco",
                original_id=existing.original_id,
                tags=existing.tags,
                time_limit=existing.time_limit,
                memory_limit=existing.memory_limit,
                execution_mode="stdin",
            )
        )
        self.session.commit()

        duplicates = database_duplicate_ids(self.session, analysis)
        selected = select_imports(analysis, 10, duplicates)

        self.assertEqual(duplicates, {first.original_id})
        self.assertEqual([problem.original_id for problem in selected], [second.original_id])
        self.assertEqual(self.session.query(Problems).count(), 1)

    def test_dry_run_cli_reports_candidates_without_writing(self):
        class DatasetRows(list):
            column_names = list(_record().keys())

        dataset = {"train": DatasetRows([_record()])}
        output = StringIO()
        with (
            patch("app.importers.taco._load_dataset", return_value=dataset),
            patch("app.importers.taco._database_session", return_value=self.session),
            redirect_stdout(output),
        ):
            result = main(["--dry-run", "--limit", "1"])

        report = json.loads(output.getvalue())
        self.assertEqual(result, 0)
        self.assertEqual(report["mode"], "dry-run")
        self.assertEqual(report["selected_for_import"], 1)
        self.assertEqual(self.session.query(Problems).count(), 0)

    def test_failed_batch_rolls_back_problem_and_test_cases(self):
        problem = analyze_record(_record(), 0).problem
        invalid_problem = replace(
            problem,
            title=None,
            original_id=f"{problem.original_id}-invalid",
        )

        with self.assertLogs("app.importers.taco", level="ERROR"):
            with self.assertRaises(IntegrityError):
                import_problems(self.session, [problem, invalid_problem], batch_size=2)

        self.assertEqual(self.session.query(Problems).count(), 0)
        self.assertEqual(self.session.query(TestCases).count(), 0)


if __name__ == "__main__":
    unittest.main()
