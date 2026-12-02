import os
import unittest
from unittest.mock import patch

for name, value in {
    "DATABASE_URL": "sqlite://",
    "DATABASE_HOSTNAME": "localhost",
    "DATABASE_PORT": "5432",
    "DATABASE_PASSWORD": "test",
    "DATABASE_NAME": "test",
    "DATABASE_USERNAME": "test",
    "SECRET_KEY": "test-only-secret",
    "ALGORITHM": "HS256",
    "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
}.items():
    os.environ[name] = value

from app import judge0
from app.config import settings
from app.routers.submissions import _execution_status, _output_matches


LANGUAGE_CATALOG = [
    {"id": 93, "name": "JavaScript (Node.js 18.15.0)"},
    {"id": 102, "name": "JavaScript (Node.js 22.08.0)"},
    {"id": 94, "name": "TypeScript (5.0.3)"},
    {"id": 101, "name": "TypeScript (5.6.2)"},
    {"id": 100, "name": "Python (3.12.5)"},
    {"id": 113, "name": "Python (3.14.0)"},
    {"id": 62, "name": "Java (OpenJDK 13.0.1)"},
    {"id": 91, "name": "Java (JDK 17.0.6)"},
    {"id": 54, "name": "C++ (GCC 9.2.0)"},
    {"id": 105, "name": "C++ (GCC 14.1.0)"},
    {"id": 50, "name": "C (GCC 9.2.0)"},
    {"id": 110, "name": "C (Clang 19.1.7)"},
    {"id": 60, "name": "Go (1.13.5)"},
    {"id": 107, "name": "Go (1.23.5)"},
    {"id": 73, "name": "Rust (1.40.0)"},
    {"id": 108, "name": "Rust (1.85.0)"},
]


class Judge0ServiceTests(unittest.TestCase):
    def setUp(self):
        judge0.clear_language_cache()
        self.settings_patcher = patch.multiple(
            settings,
            judge0_base_url="https://judge0.example",
            judge0_api_url="https://ce.judge0.com",
            judge0_auth_token=None,
            judge0_auth_user=None,
            judge0_api_key=None,
            judge0_api_host=None,
            judge0_timeout=5.0,
            judge0_language_ids=None,
        )
        self.settings_patcher.start()
        self.addCleanup(self.settings_patcher.stop)

    def test_discovers_current_language_ids_from_judge0_catalog(self):
        with patch("app.judge0._request", return_value=LANGUAGE_CATALOG):
            ids = judge0._discover_language_ids()

        self.assertEqual(
            ids,
            {
                "javascript": 102,
                "typescript": 101,
                "python": 113,
                "java": 91,
                "cpp": 105,
                "c": 110,
                "go": 107,
                "rust": 108,
            },
        )

    def test_sends_limits_then_polls_submission_token(self):
        responses = [
            {"token": "token-123", "status": {"id": 1}},
            {"stdout": "5\n", "status": {"id": 3}},
        ]
        with (
            patch("app.judge0._discover_language_ids", return_value={"python": 113}),
            patch("app.judge0._request", side_effect=responses) as request,
            patch("app.judge0.time.sleep"),
        ):
            result = judge0.execute_code(
                "print(2 + 3)",
                "python",
                "",
                time_limit=2,
                memory_limit=128000,
            )

        self.assertEqual(result["status"]["id"], 3)
        payload = request.call_args_list[0].args[1]
        self.assertEqual(payload["language_id"], 113)
        self.assertNotIn("expected_output", payload)
        self.assertEqual(payload["cpu_time_limit"], 2)
        self.assertEqual(payload["memory_limit"], 128000)
        self.assertIn("/submissions/token-123?", request.call_args_list[1].args[0])

    def test_execution_timeout_is_bounded(self):
        with (
            patch("app.judge0._discover_language_ids", return_value={"python": 113}),
            patch(
                "app.judge0._request",
                return_value={"token": "token", "status": {"id": 2}},
            ),
            patch("app.judge0.time.sleep"),
            patch("app.judge0.time.monotonic", side_effect=[0, 0, 6]),
        ):
            with self.assertRaisesRegex(judge0.Judge0Error, "JUDGE0_TIMEOUT"):
                judge0.execute_code("while True: pass", "python", "")

    def test_output_comparison_only_ignores_trailing_whitespace(self):
        self.assertTrue(_output_matches(" 1  \r\n2\t\r\n", " 1\n2"))
        self.assertFalse(_output_matches("01\n", "1\n"))
        self.assertFalse(_output_matches("Answer\n", "answer\n"))
        self.assertFalse(_output_matches(" 1\n", "1\n"))

    def test_statuses_map_to_supported_verdicts(self):
        expected = {
            3: ("Accepted", True),
            5: ("Time Limit Exceeded", False),
            6: ("Compilation Error", False),
            7: ("Runtime Error", False),
            8: ("Memory Limit Exceeded", False),
            13: ("Internal Error", False),
        }
        for status_id, result in expected.items():
            with self.subTest(status_id=status_id):
                actual = _execution_status(
                    {"status": {"id": status_id}, "stdout": "ok\n"},
                    "ok",
                )
                self.assertEqual(actual, result)

    def test_local_output_comparison_is_authoritative_for_judge0_wrong_answer(self):
        matching = _execution_status(
            {"status": {"id": 4}, "stdout": " 5 \r\n"},
            " 5\n",
        )
        different = _execution_status(
            {"status": {"id": 4}, "stdout": "05\n"},
            "5\n",
        )

        self.assertEqual(matching, ("Accepted", True))
        self.assertEqual(different, ("Wrong Answer", False))


if __name__ == "__main__":
    unittest.main()
