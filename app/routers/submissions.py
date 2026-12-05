from typing import Optional

from fastapi import APIRouter, status, HTTPException, Depends
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .. import models, oauth2
from ..config import settings
from ..database import get_db
from ..onlinecompiler_execution import (
    OnlineCompilerExecutionError,
    execute_cpp_batch as execute_onlinecompiler_batch,
)
from ..vercel_execution import (
    execute_cpp_batch as execute_vercel_batch,
    SandboxExecutionError,
)
from ..schemas import (
    CodeRunCreate,
    CodeRunResult,
    SubmissionCreate,
    SubmissionOut,
    SubmissionResult,
)


router = APIRouter(
    prefix="/submissions",
    tags=["submissions"]
)


def execute_cpp_batch(
    source_code: str,
    inputs: list[str],
    time_limit: float = 2,
    expected_outputs: list[str] | None = None,
    hidden_flags: list[bool] | None = None,
) -> list[dict]:
    if settings.execution_provider == "onlinecompiler":
        return execute_onlinecompiler_batch(
            source_code,
            inputs,
            time_limit,
            expected_outputs=expected_outputs,
            hidden_flags=hidden_flags,
        )

    return execute_vercel_batch(
        source_code,
        inputs,
        time_limit,
    )


def _output_matches(actual: str, expected: str) -> bool:

    def normalize(output: str) -> str:
        lines = output.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        normalized_lines = [line.rstrip() for line in lines]

        while normalized_lines and not normalized_lines[-1]:
            normalized_lines.pop()

        return "\n".join(normalized_lines)

    return normalize(actual) == normalize(expected)


def _judge_verdict(result: dict) -> str:

    judge_status = result.get("status") or {}

    verdicts = {
        3: "Accepted",
        4: "Wrong Answer",
        5: "Time Limit Exceeded",
        6: "Compilation Error",
        7: "Runtime Error",
        8: "Memory Limit Exceeded",
        9: "Output Limit Exceeded",
        13: "Internal Error",
    }

    return verdicts.get(judge_status.get("id"), "Internal Error")


def _execution_status(result: dict, expected_output: str) -> tuple[str, bool]:
    if result.get("hidden") is True:
        if result.get("verdict") == "accepted":
            return "Accepted", True
        return _judge_verdict(result), False

    if (result.get("status") or {}).get("id") in (3, 4):
        matches = _output_matches(
            result.get("stdout") or "",
            expected_output,
        )
        return ("Accepted" if matches else "Wrong Answer"), matches

    return _judge_verdict(result), False


def _number_or_none(value, multiplier: float = 1) -> Optional[float]:

    try:
        return float(value) * multiplier if value is not None else None

    except (TypeError, ValueError):
        return None


def _validate_language(language: str):

    if language.lower() not in ("cpp", "c++"):
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Currently only C++17 execution is supported.",
        )


def _execute(
    source_code: str,
    inputs: list[str],
    time_limit: float,
    expected_outputs: list[str] | None = None,
    hidden_flags: list[bool] | None = None,
):

    try:
        return execute_cpp_batch(
            source_code,
            inputs,
            time_limit,
            expected_outputs=expected_outputs,
            hidden_flags=hidden_flags,
        )

    except (SandboxExecutionError, OnlineCompilerExecutionError) as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        ) from error


@router.post(
    "/run",
    response_model=CodeRunResult,
    dependencies=[Depends(oauth2.get_current_user)],
)
def run_code(
    request: CodeRunCreate,
    db: Session = Depends(get_db),
):

    problem = db.query(models.Problems).filter(
        models.Problems.id == request.problem_id
    ).first()

    if not problem:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Problem not found",
        )

    if problem.execution_mode != "stdin":
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Function-mode execution is not supported yet.",
        )

    _validate_language(request.language)

    results = _execute(
        request.source_code,
        [request.stdin],
        float(problem.time_limit),
        expected_outputs=(
            [request.expected_output]
            if request.expected_output is not None
            else None
        ),
        hidden_flags=[False],
    )

    result = results[0]

    passed = None
    output_status = _judge_verdict(result)

    if (
        result["status"]["id"] in (3, 4)
        and request.expected_output is not None
    ):
        output_status, passed = _execution_status(
            result,
            request.expected_output,
        )

    return {
        "status": output_status,
        "stdout": result.get("stdout"),
        "stderr": result.get("stderr"),
        "compile_output": result.get("compile_output"),
        "execution_time": _number_or_none(result.get("time")),
        "memory_used": None,
        "passed": passed,
    }


@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    response_model=SubmissionResult,
)
def submission(
    submission: SubmissionCreate,
    db: Session = Depends(get_db),
    current_user: models.Users = Depends(oauth2.get_current_user),
):

    problem = db.query(models.Problems).filter(
        models.Problems.id == submission.problem_id
    ).first()

    if not problem:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Problem not found",
        )

    if problem.execution_mode != "stdin":
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Function-mode execution is not supported yet.",
        )

    _validate_language(submission.language)

    test_cases = db.query(models.TestCases).filter(
        models.TestCases.problem_id == submission.problem_id
    ).order_by(models.TestCases.id).all()

    if not test_cases:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No test cases are configured for this problem.",
        )

    inputs = [
        str(test_case.input_data)
        for test_case in test_cases
    ]
    expected_outputs = [
        str(test_case.expected_out)
        for test_case in test_cases
    ]
    hidden_flags = [
        bool(test_case.is_hidden)
        for test_case in test_cases
    ]

    results = _execute(
        submission.source_code,
        inputs,
        float(problem.time_limit),
        expected_outputs=expected_outputs,
        hidden_flags=hidden_flags,
    )

    passed_count = 0
    total_execution_time = 0.0
    final_result = None
    final_status = "Accepted"

    for result, test_case in zip(results, test_cases):

        test_status, passed = _execution_status(
            result,
            test_case.expected_out,
        )

        passed_count += int(passed)

        total_execution_time += (
            _number_or_none(result.get("time")) or 0
        )

        final_result = result

        if not passed:
            final_status = test_status
            break

    new_submission = models.Submission(
        user_id=current_user.id,
        problem_id=submission.problem_id,
        source_code=submission.source_code,
        language=submission.language,
        status=final_status,
        execution_time=total_execution_time,
        memory_used=None,
        stdout=final_result.get("stdout") if final_result else None,
        stderr=final_result.get("stderr") if final_result else None,
        compile_output=final_result.get("compile_output") if final_result else None,
    )

    db.add(new_submission)

    try:
        db.commit()
        db.refresh(new_submission)

    except SQLAlchemyError:
        db.rollback()
        raise

    return {
        "submission_id": new_submission.id,
        "status": new_submission.status,
        "stdout": new_submission.stdout,
        "stderr": new_submission.stderr,
        "compile_output": new_submission.compile_output,
        "execution_time": new_submission.execution_time,
        "memory_used": new_submission.memory_used,
        "test_cases_passed": passed_count,
        "test_cases_total": len(test_cases),
    }


@router.get("/", response_model=list[SubmissionOut])
def get_submissions(
    db: Session = Depends(get_db),
    current_user: models.Users = Depends(oauth2.get_current_user),
):

    return db.query(models.Submission).filter(
        models.Submission.user_id == current_user.id
    ).all()


@router.get("/{id}", response_model=SubmissionOut)
def get_submission(
    id: int,
    db: Session = Depends(get_db),
    current_user: models.Users = Depends(oauth2.get_current_user),
):

    submission = db.query(models.Submission).filter(
        models.Submission.id == id,
        models.Submission.user_id == current_user.id,
    ).first()

    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found",
        )

    return submission