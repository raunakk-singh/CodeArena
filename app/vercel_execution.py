import asyncio
import json
import os
from datetime import timedelta
from typing import Any

from dotenv import load_dotenv
from vercel import sandbox
import logging

logger = logging.getLogger(__name__)
from vercel.sandbox import (
    NetworkPolicy,
    SandboxResources,
    SnapshotSource,
)

load_dotenv()

SNAPSHOT_ID = os.getenv("VERCEL_GCC_SNAPSHOT_ID")

MAX_SOURCE_SIZE = 100_000
MAX_INPUT_SIZE = 2_000_000
MAX_TESTCASES = 50


class SandboxExecutionError(RuntimeError):
    pass


def _result(
    status_id: int,
    stdout: str = "",
    stderr: str = "",
    compile_output: str = "",
    execution_time: float | None = None,
) -> dict[str, Any]:
    return {
        "status": {"id": status_id},
        "stdout": stdout,
        "stderr": stderr,
        "compile_output": compile_output,
        "time": execution_time,
        "memory": None,
    }


RUNNER_SCRIPT = r'''
import json
import subprocess
import time

with open("inputs.json", "r", encoding="utf-8") as f:
    inputs = json.load(f)

results = []

for test_input in inputs:
    started = time.monotonic()

    try:
        process = subprocess.run(
            ["./main"],
            input=test_input,
            capture_output=True,
            text=True,
            timeout=TIME_LIMIT,
        )

        elapsed = (time.monotonic() - started) * 1000

        results.append({
            "status": {"id": 3 if process.returncode == 0 else 7},
            "stdout": process.stdout,
            "stderr": process.stderr,
            "compile_output": "",
            "time": elapsed,
            "memory": None,
        })

    except subprocess.TimeoutExpired as error:
        elapsed = (time.monotonic() - started) * 1000

        stdout = error.stdout or ""
        stderr = error.stderr or ""

        if isinstance(stdout, bytes):
            stdout = stdout.decode(errors="replace")

        if isinstance(stderr, bytes):
            stderr = stderr.decode(errors="replace")

        results.append({
            "status": {"id": 5},
            "stdout": stdout,
            "stderr": stderr,
            "compile_output": "",
            "time": elapsed,
            "memory": None,
        })

print(json.dumps(results))
'''


async def _execute_batch(
    source_code: str,
    inputs: list[str],
    time_limit: float,
) -> list[dict[str, Any]]:

    if not SNAPSHOT_ID:
        raise SandboxExecutionError(
            "VERCEL_GCC_SNAPSHOT_ID is not configured."
        )

    if len(source_code.encode("utf-8")) > MAX_SOURCE_SIZE:
        raise SandboxExecutionError("Source code is too large.")

    if len(inputs) > MAX_TESTCASES:
        raise SandboxExecutionError("Too many testcases.")

    for value in inputs:
        if len(value.encode("utf-8")) > MAX_INPUT_SIZE:
            raise SandboxExecutionError("Testcase input is too large.")

    if not 0 < time_limit <= 30:
        raise SandboxExecutionError("Invalid execution time limit.")

    try:
        async with sandbox.create_sandbox(
            source=SnapshotSource(snapshot_id=SNAPSHOT_ID),
            persistent=False,
            network_policy=NetworkPolicy.deny_all(),
            execution_time_limit=timedelta(minutes=5),
            resources=SandboxResources(
                vcpus=1,
                memory=2048,
            ),
        ) as box:

            await box.fs.write_text("main.cpp", source_code)

            compilation = await box.run_command(
                "g++",
                [
                    "-std=c++17",
                    "-O2",
                    "-pipe",
                    "main.cpp",
                    "-o",
                    "main",
                ],
                capture_output=True,
                kill_after=30,
            )

            if compilation.returncode != 0:
                error = compilation.stderr.decode(errors="replace")

                compile_result = _result(
                    6,
                    stderr=error,
                    compile_output=error,
                )

                return [compile_result for _ in inputs]

            runner = RUNNER_SCRIPT.replace(
                "TIME_LIMIT",
                repr(float(time_limit)),
            )

            await box.fs.write_text("runner.py", runner)

            await box.fs.write_text(
                "inputs.json",
                json.dumps(inputs),
            )

            batch_timeout = min(
                300,
                (time_limit + 2) * len(inputs) + 30,
            )

            execution = await box.run_command(
                "python3",
                ["runner.py"],
                capture_output=True,
                kill_after=batch_timeout,
            )

            if execution.returncode != 0:
                error = execution.stderr.decode(errors="replace")
                raise SandboxExecutionError(
                    f"Batch execution failed: {error[:2000]}"
                )

            output = execution.stdout.decode(errors="replace")

            try:
                results = json.loads(output)
            except json.JSONDecodeError as error:
                raise SandboxExecutionError(
                    "Invalid batch execution response."
                ) from error

            if not isinstance(results, list) or len(results) != len(inputs):
                raise SandboxExecutionError(
                    "Incomplete batch execution response."
                )

            return results
    except SandboxExecutionError:
        raise

    except Exception as error:
        logger.exception("Vercel Sandbox execution failed")
        raise SandboxExecutionError(
            "Vercel Sandbox execution failed."
        ) from error


def execute_cpp_batch(
    source_code: str,
    inputs: list[str],
    time_limit: float = 2,
) -> list[dict[str, Any]]:

    return asyncio.run(
        _execute_batch(
            source_code,
            inputs,
            time_limit,
        )
    )