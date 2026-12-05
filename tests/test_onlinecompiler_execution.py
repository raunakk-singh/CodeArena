import asyncio
import json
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
    os.environ.setdefault(name, value)

import httpx

from app.config import settings
from app.onlinecompiler_execution import (
    OnlineCompilerExecutionError,
    _execute_cpp_batch,
    _max_tests_per_request,
    _normalize_results,
)


def _visible_result(
    verdict="accepted",
    output="30\n",
    error="",
    exit_code=0,
    **extra,
):
    return {
        "verdict": verdict,
        "hidden": False,
        "time": "0.015",
        "memory": "1024",
        "exit_code": exit_code,
        "signal": None,
        "output": output,
        "error": error,
        "truncated": False,
        **extra,
    }


def _response(tests, verdict="accepted", **extra):
    return {
        "verdict": verdict,
        "score": 100,
        "passed": len(tests),
        "total": len(tests),
        "compile_error": None,
        "tests": tests,
        **extra,
    }


class OnlineCompilerExecutionTests(unittest.TestCase):
    def setUp(self):
        self.settings_patcher = patch.multiple(
            settings,
            onlinecompiler_api_key="test-api-key",
            onlinecompiler_base_url="https://api.onlinecompiler.test",
        )
        self.settings_patcher.start()
        self.addCleanup(self.settings_patcher.stop)

    def _execute(self, handler, inputs=None, **kwargs):
        transport = httpx.MockTransport(handler)
        return asyncio.run(
            _execute_cpp_batch(
                "int main() { return 0; }",
                inputs or ["10 20\n"],
                2,
                transport=transport,
                **kwargs,
            )
        )

    def test_posts_cpp17_tests_with_bare_api_key_and_normalizes_output(self):
        requests = []

        def handler(request):
            requests.append(request)
            return httpx.Response(
                200,
                json=_response([_visible_result()]),
            )

        results = self._execute(
            handler,
            expected_outputs=["30\n"],
            hidden_flags=[False],
        )

        request = requests[0]
        payload = json.loads(request.content)
        self.assertEqual(request.url.path, "/api/run-tests/")
        self.assertEqual(request.headers["Authorization"], "test-api-key")
        self.assertNotIn("Bearer ", request.headers["Authorization"])
        self.assertEqual(payload["compiler"], "g++-15")
        self.assertEqual(payload["time_limit"], 2)
        self.assertEqual(payload["checker"], "trim")
        self.assertFalse(payload["stop_on_failure"])
        self.assertEqual(
            payload["tests"],
            [
                {
                    "input": "10 20\n",
                    "expected_output": "30\n",
                    "hidden": False,
                }
            ],
        )
        self.assertEqual(results[0]["status"]["id"], 3)
        self.assertEqual(results[0]["stdout"], "30\n")
        self.assertEqual(results[0]["time"], 15)
        self.assertEqual(results[0]["exit_code"], 0)

    def test_empty_stdin_is_sent_as_an_empty_string(self):
        payloads = []

        def handler(request):
            payloads.append(json.loads(request.content))
            return httpx.Response(
                200,
                json=_response([_visible_result(output="")]),
            )

        self._execute(
            handler,
            inputs=[""],
            expected_outputs=[""],
            hidden_flags=[False],
        )
        self.assertEqual(payloads[0]["tests"][0]["input"], "")

    def test_batches_within_free_plan_and_time_budget(self):
        request_sizes = []

        def handler(request):
            tests = json.loads(request.content)["tests"]
            request_sizes.append(len(tests))
            results = []
            for test in tests:
                results.append(
                    {
                        "verdict": "accepted",
                        "hidden": test["hidden"],
                        "time": "0.01",
                        "memory": "1000",
                        "exit_code": 0,
                        "signal": None,
                        "output": test["expected_output"],
                        "error": "",
                        "truncated": False,
                    }
                )
            return httpx.Response(200, json=_response(results))

        results = asyncio.run(
            _execute_cpp_batch(
                "int main() { return 0; }",
                [str(index) for index in range(35)],
                2,
                expected_outputs=[str(index) for index in range(35)],
                hidden_flags=[False] * 35,
                transport=httpx.MockTransport(handler),
            )
        )

        self.assertEqual(request_sizes, [32, 3])
        self.assertEqual(len(results), 35)
        self.assertEqual(_max_tests_per_request(2), 32)
        self.assertEqual(_max_tests_per_request(30), 4)

    def test_hidden_results_do_not_include_output_or_diagnostics(self):
        hidden_result = {
            "verdict": "accepted",
            "hidden": True,
        }

        results = _normalize_results(
            _response([hidden_result]),
            [
                {
                    "input": "secret input",
                    "expected_output": "secret expected output",
                    "hidden": True,
                }
            ],
        )

        self.assertIsNone(results[0]["stdout"])
        self.assertIsNone(results[0]["stderr"])
        self.assertNotIn("secret input", str(results[0]))
        self.assertNotIn("secret expected output", str(results[0]))

    def test_maps_wrong_answer_compile_runtime_and_timeout_verdicts(self):
        provider_tests = [
            _visible_result("wrong_answer", output="29\n"),
            {"verdict": "compilation_error", "hidden": False},
            _visible_result("runtime_error", error="crashed", exit_code=1),
            _visible_result(
                "time_limit_exceeded",
                error="timed out",
                exit_code=124,
            ),
        ]
        results = _normalize_results(
            _response(
                provider_tests,
                verdict="wrong_answer",
                compile_error="compiler diagnostics",
            ),
            [
                {"input": "", "expected_output": "30", "hidden": False}
                for _ in provider_tests
            ],
        )

        self.assertEqual(
            [result["status"]["id"] for result in results],
            [4, 6, 7, 5],
        )
        self.assertEqual(results[1]["compile_output"], "compiler diagnostics")
        self.assertEqual(results[2]["stderr"], "crashed")
        self.assertEqual(results[3]["exit_code"], 124)

    def test_ignores_empty_expected_output_for_run_only(self):
        result = _normalize_results(
            _response([_visible_result("wrong_answer", output="some output")]),
            [
                {
                    "input": "",
                    "expected_output": "",
                    "hidden": False,
                }
            ],
            ignore_output_verdict=True,
        )[0]
        self.assertEqual(result["status"]["id"], 3)

    def test_empty_expected_output_still_judges_submissions(self):
        result = _normalize_results(
            _response(
                [_visible_result("wrong_answer", output="unexpected output")]
            ),
            [
                {
                    "input": "",
                    "expected_output": "",
                    "hidden": False,
                }
            ],
        )[0]
        self.assertEqual(result["status"]["id"], 4)

    def test_rate_limit_retry_reuses_idempotency_key(self):
        requests = []

        def handler(request):
            requests.append(request)
            if len(requests) == 1:
                return httpx.Response(
                    429,
                    headers={"Retry-After": "0"},
                    json={"error": "busy"},
                )
            return httpx.Response(
                200,
                json=_response([_visible_result()]),
            )

        results = self._execute(
            handler,
            expected_outputs=["30"],
            hidden_flags=[False],
        )

        self.assertEqual(len(requests), 2)
        self.assertEqual(
            requests[0].headers["Idempotency-Key"],
            requests[1].headers["Idempotency-Key"],
        )
        self.assertEqual(results[0]["status"]["id"], 3)

    def test_unauthorized_provider_response_is_surfaced_without_secret(self):
        def handler(_request):
            return httpx.Response(
                403,
                json={"error": "not authorized"},
            )

        with self.assertRaisesRegex(
            OnlineCompilerExecutionError,
            "credentials or access",
        ) as error:
            self._execute(handler)
        self.assertNotIn("test-api-key", str(error.exception))

    def test_provider_unavailable_is_surfaced(self):
        def handler(_request):
            return httpx.Response(503, json={"error": "unavailable"})

        with self.assertRaisesRegex(
            OnlineCompilerExecutionError,
            "temporarily busy",
        ):
            self._execute(handler)

    def test_rate_limit_without_retry_after_is_surfaced(self):
        def handler(_request):
            return httpx.Response(429, json={"error": "monthly quota"})

        with self.assertRaisesRegex(
            OnlineCompilerExecutionError,
            "rate or account limit",
        ):
            self._execute(handler)

    def test_provider_timeout_is_surfaced_without_automatic_replay(self):
        requests = []

        def handler(request):
            requests.append(request)
            raise httpx.ReadTimeout("response timed out")

        with self.assertRaisesRegex(
            OnlineCompilerExecutionError,
            "timed out",
        ):
            self._execute(handler)
        self.assertEqual(len(requests), 1)

    def test_malformed_provider_results_are_rejected(self):
        def handler(_request):
            return httpx.Response(200, json={"verdict": "accepted"})

        with self.assertRaisesRegex(
            OnlineCompilerExecutionError,
            "incomplete test result",
        ):
            self._execute(handler)

    def test_missing_api_key_fails_before_network_request(self):
        with patch.object(settings, "onlinecompiler_api_key", None):
            with self.assertRaisesRegex(
                OnlineCompilerExecutionError,
                "ONLINECOMPILER_API_KEY is not configured",
            ):
                asyncio.run(
                    _execute_cpp_batch(
                        "int main() { return 0; }",
                        [""],
                        2,
                        transport=httpx.MockTransport(
                            lambda _request: self.fail(
                                "request must not be sent"
                            )
                        ),
                    )
                )


if __name__ == "__main__":
    unittest.main()
