import asyncio
import logging
import math
import uuid
from typing import Any
from urllib.parse import urlparse

import httpx

from .config import settings


logger = logging.getLogger(__name__)

COMPILER_ID = "g++-15"
MAX_SOURCE_SIZE = 100_000
MAX_INPUT_SIZE = 5 * 1024 * 1024
MAX_EXPECTED_OUTPUT_SIZE = 64 * 1024
MAX_TEST_DATA_SIZE = 32 * 1024 * 1024
MAX_TESTCASES = 50
FREE_MAX_TESTS_PER_REQUEST = 32
FREE_RUNS_AT_ONCE = 4
REQUEST_BUDGET_SECONDS = 60
TEST_START_CUTOFF_SECONDS = 45
RUN_ROUND_OVERHEAD_SECONDS = 3

VERDICT_STATUS_IDS = {
    "accepted": 3,
    "wrong_answer": 4,
    "time_limit_exceeded": 5,
    "compilation_error": 6,
    "runtime_error": 7,
    "memory_limit_exceeded": 8,
    "output_limit_exceeded": 9,
    "internal_error": 13,
    "skipped": 13,
}


class OnlineCompilerExecutionError(RuntimeError):
    pass


def _base_url() -> str:
    value = settings.onlinecompiler_base_url.strip().rstrip("/")
    parsed = urlparse(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise OnlineCompilerExecutionError(
            "ONLINECOMPILER_BASE_URL must be an absolute HTTPS URL."
        )
    return value


def _api_key() -> str:
    value = settings.onlinecompiler_api_key
    if not value or not value.strip():
        raise OnlineCompilerExecutionError(
            "ONLINECOMPILER_API_KEY is not configured."
        )
    return value.strip()


def _validate_time_limit(time_limit: float) -> float:
    value = float(time_limit)
    if not math.isfinite(value) or not 0 < value <= 30:
        raise OnlineCompilerExecutionError(
            "The execution time limit must be greater than 0 and at most 30 seconds."
        )
    return value


def _max_tests_per_request(time_limit: float) -> int:
    round_duration = time_limit + RUN_ROUND_OVERHEAD_SECONDS
    max_rounds = min(
        math.floor(REQUEST_BUDGET_SECONDS / round_duration),
        math.floor(TEST_START_CUTOFF_SECONDS / round_duration) + 1,
    )
    return min(
        FREE_MAX_TESTS_PER_REQUEST,
        FREE_RUNS_AT_ONCE * max(1, max_rounds),
    )


def _prepare_tests(
    source_code: str,
    inputs: list[str],
    expected_outputs: list[str] | None,
    hidden_flags: list[bool] | None,
    time_limit: float,
) -> list[list[dict[str, Any]]]:
    source_size = len(source_code.encode("utf-8"))
    if source_size > MAX_SOURCE_SIZE:
        raise OnlineCompilerExecutionError("Source code is too large.")
    if "\x00" in source_code:
        raise OnlineCompilerExecutionError("Source code must not contain NUL bytes.")
    if not inputs:
        raise OnlineCompilerExecutionError("At least one test input is required.")
    if len(inputs) > MAX_TESTCASES:
        raise OnlineCompilerExecutionError("Too many test cases.")
    if expected_outputs is not None and len(expected_outputs) != len(inputs):
        raise OnlineCompilerExecutionError(
            "The number of expected outputs does not match the test inputs."
        )
    if hidden_flags is not None and len(hidden_flags) != len(inputs):
        raise OnlineCompilerExecutionError(
            "The number of hidden-test flags does not match the test inputs."
        )

    max_tests = _max_tests_per_request(time_limit)
    batches: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    current_size = 0

    for index, input_data in enumerate(inputs):
        expected_output = (
            expected_outputs[index] if expected_outputs is not None else ""
        )
        hidden = hidden_flags[index] if hidden_flags is not None else False

        if not isinstance(input_data, str) or not isinstance(expected_output, str):
            raise OnlineCompilerExecutionError(
                "Test inputs and expected outputs must be strings."
            )
        if type(hidden) is not bool:
            raise OnlineCompilerExecutionError(
                "Hidden-test flags must be booleans."
            )
        if "\x00" in input_data:
            raise OnlineCompilerExecutionError("Test input must not contain NUL bytes.")

        input_size = len(input_data.encode("utf-8"))
        expected_size = len(expected_output.encode("utf-8"))
        if input_size > MAX_INPUT_SIZE:
            raise OnlineCompilerExecutionError("Test input is too large.")
        if expected_size > MAX_EXPECTED_OUTPUT_SIZE:
            raise OnlineCompilerExecutionError("Expected output is too large.")

        test_size = input_size + expected_size
        if test_size > MAX_TEST_DATA_SIZE:
            raise OnlineCompilerExecutionError("Test data is too large.")
        if current and (
            len(current) >= max_tests
            or current_size + test_size > MAX_TEST_DATA_SIZE
        ):
            batches.append(current)
            current = []
            current_size = 0

        current.append(
            {
                "input": input_data,
                "expected_output": expected_output,
                "hidden": hidden,
            }
        )
        current_size += test_size

    if current:
        batches.append(current)
    return batches


def _retry_after_seconds(response: httpx.Response) -> float | None:
    value = response.headers.get("Retry-After")
    if value is None:
        return None
    try:
        delay = float(value)
    except ValueError:
        return None
    return delay if math.isfinite(delay) and delay >= 0 else None


def _http_error(response: httpx.Response) -> OnlineCompilerExecutionError:
    status_code = response.status_code
    retry_after = _retry_after_seconds(response)

    if status_code in (401, 403, 404):
        message = (
            f"OnlineCompiler rejected the API credentials or access (HTTP {status_code})."
        )
    elif status_code == 429:
        message = "OnlineCompiler rate or account limit reached (HTTP 429)."
    elif status_code == 503:
        message = "OnlineCompiler is temporarily busy (HTTP 503)."
    elif status_code >= 500:
        message = f"OnlineCompiler is unavailable (HTTP {status_code})."
    else:
        message = f"OnlineCompiler rejected the execution request (HTTP {status_code})."

    if retry_after is not None:
        message += f" Retry after {retry_after:g} seconds."
    return OnlineCompilerExecutionError(message)


def _seconds_to_milliseconds(value: Any) -> float | None:
    if value is None:
        return None
    try:
        seconds = float(value)
    except (TypeError, ValueError) as error:
        raise OnlineCompilerExecutionError(
            "OnlineCompiler returned an invalid execution time."
        ) from error
    if not math.isfinite(seconds) or seconds < 0:
        raise OnlineCompilerExecutionError(
            "OnlineCompiler returned an invalid execution time."
        )
    return seconds * 1000


def _normalize_results(
    payload: Any,
    requested_tests: list[dict[str, Any]],
    ignore_output_verdict: bool = False,
) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        raise OnlineCompilerExecutionError(
            "OnlineCompiler returned an invalid response."
        )
    overall_verdict = payload.get("verdict")
    if overall_verdict == "incomplete":
        raise OnlineCompilerExecutionError(
            "OnlineCompiler could not start all test cases; retry the submission."
        )
    if (
        not isinstance(overall_verdict, str)
        or overall_verdict not in VERDICT_STATUS_IDS
    ):
        raise OnlineCompilerExecutionError(
            "OnlineCompiler returned an unknown overall verdict."
        )

    provider_tests = payload.get("tests")
    if not isinstance(provider_tests, list) or len(provider_tests) != len(
        requested_tests
    ):
        raise OnlineCompilerExecutionError(
            "OnlineCompiler returned an incomplete test result."
        )

    compile_error = payload.get("compile_error")
    if compile_error is not None and not isinstance(compile_error, str):
        raise OnlineCompilerExecutionError(
            "OnlineCompiler returned an invalid compilation error."
        )

    normalized: list[dict[str, Any]] = []
    for result, requested in zip(provider_tests, requested_tests):
        if not isinstance(result, dict):
            raise OnlineCompilerExecutionError(
                "OnlineCompiler returned an invalid test result."
            )
        verdict = result.get("verdict")
        if not isinstance(verdict, str) or verdict not in VERDICT_STATUS_IDS:
            raise OnlineCompilerExecutionError(
                "OnlineCompiler returned an unknown test verdict."
            )
        if result.get("hidden") is not requested["hidden"]:
            raise OnlineCompilerExecutionError(
                "OnlineCompiler returned mismatched hidden-test metadata."
            )

        hidden = requested["hidden"]
        if hidden:
            stdout = None
            stderr = None
            execution_time = None
            exit_code = None
            signal = None
            memory = None
            output_truncated = False
        else:
            if verdict not in (
                "compilation_error",
                "internal_error",
                "skipped",
            ) and not all(
                field in result
                for field in ("output", "error", "time", "exit_code")
            ):
                raise OnlineCompilerExecutionError(
                    "OnlineCompiler returned an incomplete test result."
                )
            stdout = result.get("output", "")
            stderr = result.get("error", "")
            if not isinstance(stdout, str) or not isinstance(stderr, str):
                raise OnlineCompilerExecutionError(
                    "OnlineCompiler returned invalid test output."
                )
            execution_time = _seconds_to_milliseconds(result.get("time"))
            exit_code = result.get("exit_code")
            if exit_code is not None and type(exit_code) is not int:
                raise OnlineCompilerExecutionError(
                    "OnlineCompiler returned an invalid exit code."
                )
            if verdict not in (
                "compilation_error",
                "internal_error",
                "skipped",
            ) and (execution_time is None or type(exit_code) is not int):
                raise OnlineCompilerExecutionError(
                    "OnlineCompiler returned an incomplete test result."
                )
            signal = result.get("signal")
            if signal is not None and type(signal) is not int:
                raise OnlineCompilerExecutionError(
                    "OnlineCompiler returned an invalid signal."
                )
            memory = result.get("memory")
            output_truncated = result.get("truncated", False)
            if type(output_truncated) is not bool:
                raise OnlineCompilerExecutionError(
                    "OnlineCompiler returned invalid truncation metadata."
                )

        status_id = VERDICT_STATUS_IDS[verdict]
        if (
            ignore_output_verdict
            and verdict == "wrong_answer"
            and exit_code == 0
        ):
            status_id = VERDICT_STATUS_IDS["accepted"]

        item_compile_error = (
            compile_error
            if verdict == "compilation_error"
            else ""
        )
        normalized.append(
            {
                "status": {"id": status_id},
                "stdout": stdout,
                "stderr": stderr,
                "compile_output": item_compile_error,
                "time": execution_time,
                "memory": memory,
                "exit_code": exit_code,
                "signal": signal,
                "truncated": output_truncated,
                "verdict": verdict,
                "hidden": hidden,
            }
        )
    return normalized


async def _request_tests_batch(
    client: httpx.AsyncClient,
    source_code: str,
    tests: list[dict[str, Any]],
    time_limit: float,
    ignore_output_verdict: bool,
) -> list[dict[str, Any]]:
    body = {
        "compiler": COMPILER_ID,
        "code": source_code,
        "tests": tests,
        "time_limit": time_limit,
        "checker": "trim",
        "scoring": "all_or_nothing",
        "stop_on_failure": False,
    }
    headers = {"Idempotency-Key": f"codearena-{uuid.uuid4().hex}"}

    for attempt in range(3):
        try:
            response = await client.post(
                "/api/run-tests/",
                json=body,
                headers=headers,
            )
        except httpx.TimeoutException as error:
            logger.warning("OnlineCompiler request timed out")
            raise OnlineCompilerExecutionError(
                "OnlineCompiler execution timed out before returning a result."
            ) from error
        except httpx.RequestError as error:
            logger.warning(
                "OnlineCompiler request failed (%s)",
                type(error).__name__,
            )
            raise OnlineCompilerExecutionError(
                "OnlineCompiler could not be reached."
            ) from error

        if response.status_code in (429, 503):
            delay = _retry_after_seconds(response)
            if attempt < 2 and delay is not None and delay <= 10:
                await asyncio.sleep(delay)
                continue
        if not response.is_success:
            raise _http_error(response)

        try:
            result = response.json()
        except ValueError as error:
            raise OnlineCompilerExecutionError(
                "OnlineCompiler returned invalid JSON."
            ) from error
        return _normalize_results(
            result,
            tests,
            ignore_output_verdict=ignore_output_verdict,
        )

    raise OnlineCompilerExecutionError(
        "OnlineCompiler remained busy after bounded retries."
    )


async def _execute_cpp_batch(
    source_code: str,
    inputs: list[str],
    time_limit: float,
    expected_outputs: list[str] | None = None,
    hidden_flags: list[bool] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[dict[str, Any]]:
    api_key = _api_key()
    base_url = _base_url()
    validated_time_limit = _validate_time_limit(time_limit)
    batches = _prepare_tests(
        source_code,
        inputs,
        expected_outputs,
        hidden_flags,
        validated_time_limit,
    )
    timeout = httpx.Timeout(70.0, connect=5.0)
    results: list[dict[str, Any]] = []

    async with httpx.AsyncClient(
        base_url=base_url,
        headers={"Authorization": api_key},
        timeout=timeout,
        transport=transport,
    ) as client:
        for batch in batches:
            results.extend(
                await _request_tests_batch(
                    client,
                    source_code,
                    batch,
                    validated_time_limit,
                    ignore_output_verdict=expected_outputs is None,
                )
            )
    return results


def execute_cpp_batch(
    source_code: str,
    inputs: list[str],
    time_limit: float = 2,
    expected_outputs: list[str] | None = None,
    hidden_flags: list[bool] | None = None,
) -> list[dict[str, Any]]:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(
            _execute_cpp_batch(
                source_code,
                inputs,
                time_limit,
                expected_outputs=expected_outputs,
                hidden_flags=hidden_flags,
            )
        )
    raise OnlineCompilerExecutionError(
        "OnlineCompiler execution cannot start inside an active event loop."
    )
