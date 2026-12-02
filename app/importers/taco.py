"""Analyze and explicitly import compatible records from TACO_subset."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import logging
import math
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional
from urllib.parse import urlparse

from sqlalchemy.exc import SQLAlchemyError


DATASET_NAME = "zhouxiangxin/TACO_subset"
SOURCE = "taco"
IMPORT_TARGETS = {"Easy": 150, "Medium": 225, "Hard": 125}
MAX_IMPORT_LIMIT = sum(IMPORT_TARGETS.values())
DEFAULT_TIME_LIMIT = 2.0
DEFAULT_MEMORY_LIMIT = 128000

LOGGER = logging.getLogger("app.importers.taco")

DIFFICULTY_MAP = {
    "EASY": "Easy",
    "MEDIUM": "Medium",
    "MEDIUM_HARD": "Hard",
    "HARD": "Hard",
    "VERY_HARD": "Hard",
}

FUNCTION_MARKERS = (
    re.compile(r"\byour task is to complete the (?:function|method)\b", re.I),
    re.compile(r"\bcomplete the (?:function|method)\b", re.I),
    re.compile(r"\byou don't need to read input or print\b", re.I),
    re.compile(r"\byou do not need to read input or print\b", re.I),
    re.compile(r"\bwrite a function\b", re.I),
    re.compile(r"\bimplement the (?:function|method)\b", re.I),
)
INTERACTIVE_MARKERS = (
    re.compile(r"\binteractive problem\b", re.I),
    re.compile(r"\binteractor\b", re.I),
    re.compile(r"\byour program must interact\b", re.I),
)
CUSTOM_CHECKER_MARKERS = (
    re.compile(r"\bspecial judge\b", re.I),
    re.compile(r"\bcustom checker\b", re.I),
    re.compile(r"\boutput checker\b", re.I),
    re.compile(r"\bany valid answer\b", re.I),
    re.compile(r"\boutput (?:may|can|could) be in any order\b", re.I),
    re.compile(r"\bprint (?:the )?(?:answer|values) in any order\b", re.I),
)
EXAMPLE_HEADING = re.compile(
    r"(?im)^\s*(?:example\s*\d*|sample(?!\s+(?:input|output))\s*\d*)\s*[:.]"
)
SAMPLE_INPUT_HEADING = re.compile(r"(?im)^\s*sample\s+input\s*\d*\s*[:.]")


@dataclass(frozen=True)
class TestCaseData:
    input_data: str
    expected_out: str
    is_hidden: bool


@dataclass(frozen=True)
class PreparedProblem:
    title: str
    description: str
    difficulty: str
    constraints: str
    input_format: str
    output_format: str
    source_url: Optional[str]
    original_id: str
    tags: list[str]
    time_limit: float
    memory_limit: int
    execution_mode: str
    starter_code: None
    test_cases: tuple[TestCaseData, ...]


@dataclass
class RecordAnalysis:
    record_index: int
    original_id: str
    compatible: bool
    difficulty: Optional[str]
    function_based: bool
    missing_test_cases: bool
    missing_metadata: list[str] = field(default_factory=list)
    rejection_reasons: list[str] = field(default_factory=list)
    duplicate_in_dataset: bool = False
    problem: Optional[PreparedProblem] = None


@dataclass
class DatasetAnalysis:
    dataset_name: str
    splits: dict[str, int]
    columns: dict[str, list[str]]
    records: list[RecordAnalysis]

    def summary(self, database_duplicates: Optional[set[str]] = None) -> dict[str, Any]:
        database_duplicates = database_duplicates or set()
        rejection_reasons: Counter[str] = Counter()
        missing_metadata: Counter[str] = Counter()
        compatible_by_difficulty: Counter[str] = Counter()
        compatible_records = 0
        missing_test_cases = 0
        function_based = 0
        dataset_duplicates = 0
        database_duplicate_records = 0

        for record in self.records:
            rejection_reasons.update(record.rejection_reasons)
            missing_metadata.update(record.missing_metadata)
            missing_test_cases += int(record.missing_test_cases)
            function_based += int(record.function_based)
            dataset_duplicates += int(record.duplicate_in_dataset)
            if (
                record.original_id in database_duplicates
                and not record.duplicate_in_dataset
            ):
                database_duplicate_records += 1
            if record.compatible and not record.duplicate_in_dataset:
                compatible_records += 1
                if record.difficulty:
                    compatible_by_difficulty[record.difficulty] += 1

        available_after_database_duplicates: Counter[str] = Counter()
        for record in self.records:
            if (
                record.compatible
                and not record.duplicate_in_dataset
                and record.original_id not in database_duplicates
                and record.difficulty
            ):
                available_after_database_duplicates[record.difficulty] += 1

        return {
            "dataset": self.dataset_name,
            "splits": self.splits,
            "columns": self.columns,
            "total_records": len(self.records),
            "compatible_records": compatible_records,
            "incompatible_records": len(self.records) - compatible_records - dataset_duplicates,
            "rejection_reasons": dict(sorted(rejection_reasons.items())),
            "compatible_difficulty_counts": {
                difficulty: compatible_by_difficulty[difficulty]
                for difficulty in IMPORT_TARGETS
            },
            "problems_missing_test_cases": missing_test_cases,
            "function_based_problems": function_based,
            "duplicate_records_in_dataset": dataset_duplicates,
            "duplicate_records_in_database": database_duplicate_records,
            "problems_with_missing_metadata": dict(sorted(missing_metadata.items())),
            "available_after_database_duplicates": {
                difficulty: available_after_database_duplicates[difficulty]
                for difficulty in IMPORT_TARGETS
            },
            "target_counts": IMPORT_TARGETS,
            "target_shortages": {
                difficulty: max(
                    0,
                    target - available_after_database_duplicates[difficulty],
                )
                for difficulty, target in IMPORT_TARGETS.items()
            },
            "rejected_records": [
                {
                    "record_index": record.record_index,
                    "original_id": record.original_id,
                    "reasons": record.rejection_reasons,
                }
                for record in self.records
                if record.rejection_reasons
            ],
        }


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _parse_tags(value: Any) -> list[str]:
    if isinstance(value, list):
        parsed = value
    elif isinstance(value, str) and value.strip():
        try:
            parsed = ast.literal_eval(value)
        except (ValueError, SyntaxError):
            return []
    else:
        return []

    if not isinstance(parsed, (list, tuple, set)):
        return []
    return list(dict.fromkeys(item.strip() for item in parsed if isinstance(item, str) and item.strip()))


def _difficulty(value: Any) -> Optional[str]:
    return DIFFICULTY_MAP.get(_text(value).upper().replace(" ", "_"))


def _identity(record: dict[str, Any]) -> str:
    source_url = _valid_source_url(record.get("url"))
    identity_fields = {
        "source": _text(record.get("source")).lower(),
        "url": source_url,
    }
    if source_url is None:
        identity_fields.update(
            {
                "name": _text(record.get("name")),
                "question": _text(record.get("question")),
                "input_output": _text(record.get("input_output")),
            }
        )
    fingerprint = json.dumps(
        identity_fields,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(fingerprint).hexdigest()


def _title(record: dict[str, Any], question: str) -> str:
    name = _text(record.get("name"))
    if name:
        return name[:200].strip()

    first_line = next((line.strip() for line in question.splitlines() if line.strip()), "")
    first_sentence = re.split(r"(?<=[.!?])\s+", first_line, maxsplit=1)[0].strip()
    if len(first_sentence) > 200:
        return first_sentence[:197].rstrip() + "..."
    return first_sentence


def _extract_section(question: str, heading: str) -> str:
    lines = question.splitlines()
    heading_pattern = re.compile(
        rf"^\s*(?:#+\s*)?{re.escape(heading)}\s*:?\s*(.*?)\s*$",
        re.I,
    )
    next_section = re.compile(
        r"^\s*(?:#+\s*)?(?:constraints?|input(?:\s+format)?|output(?:\s+format)?|"
        r"examples?|sample(?:\s+input|\s+output)?|your task|expected|note|explanation)"
        r"\s*:?\s*$",
        re.I,
    )
    for index, line in enumerate(lines):
        match = heading_pattern.match(line)
        if not match:
            continue
        section_lines = [match.group(1)] if match.group(1) else []
        for following in lines[index + 1 :]:
            if next_section.match(following):
                break
            section_lines.append(following)
        return "\n".join(section_lines).strip()
    return ""


def _example_blocks(question: str) -> list[str]:
    matches = list(EXAMPLE_HEADING.finditer(question))
    stop_pattern = re.compile(
        r"(?im)^\s*(?:your task|constraints?|input format|output format|"
        r"expected(?: time| auxiliary)?|note)\s*:?"
    )
    blocks = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(question)
        stop = stop_pattern.search(question, match.end(), end)
        if stop:
            end = stop.start()
        blocks.append(question[match.start() : end])
    if blocks:
        return blocks

    sample_inputs = list(SAMPLE_INPUT_HEADING.finditer(question))
    for index, match in enumerate(sample_inputs):
        end = (
            sample_inputs[index + 1].start()
            if index + 1 < len(sample_inputs)
            else len(question)
        )
        stop = stop_pattern.search(question, match.end(), end)
        if stop:
            end = stop.start()
        blocks.append(question[match.start() : end])
    return blocks


def _compact(value: str) -> str:
    return re.sub(r"\s+", "", value).casefold()


def _is_public_example(question: str, input_data: str, expected_out: str) -> bool:
    input_compact = _compact(input_data)
    output_compact = _compact(expected_out)
    if not input_compact or not output_compact:
        return False
    return any(
        input_compact in _compact(block) and output_compact in _compact(block)
        for block in _example_blocks(question)
    )


def _test_cases(record: dict[str, Any], question: str) -> tuple[list[TestCaseData], bool, list[str]]:
    reasons: list[str] = []
    raw_io = record.get("input_output")
    if isinstance(raw_io, str):
        try:
            io_data = json.loads(raw_io)
        except json.JSONDecodeError:
            return [], True, ["malformed input_output JSON"]
    elif isinstance(raw_io, dict):
        io_data = raw_io
    else:
        return [], True, ["missing or invalid input_output data"]

    if not isinstance(io_data, dict):
        return [], True, ["input_output must be a JSON object"]

    inputs = io_data.get("inputs")
    outputs = io_data.get("outputs")
    if not isinstance(inputs, list) or not isinstance(outputs, list):
        return [], True, ["input_output inputs/outputs must be arrays"]
    if len(inputs) != len(outputs):
        return [], True, ["input/output test-case counts differ"]
    if not inputs:
        return [], True, ["no test cases"]

    cases: list[TestCaseData] = []
    seen: set[tuple[str, str]] = set()
    for input_data, expected_out in zip(inputs, outputs):
        if not isinstance(input_data, str) or not isinstance(expected_out, str):
            reasons.append("test-case input/output must be strings")
            continue
        pair = (input_data, expected_out)
        if pair in seen:
            continue
        seen.add(pair)
        cases.append(
            TestCaseData(
                input_data=input_data,
                expected_out=expected_out,
                is_hidden=not _is_public_example(question, input_data, expected_out),
            )
        )

    if reasons:
        return [], not cases, reasons
    if not cases:
        return [], True, ["no valid test cases"]
    return cases, False, []


def _time_limit(value: Any) -> Optional[float]:
    raw = _text(value)
    if not raw:
        return None
    numbers = re.findall(r"\d+(?:\.\d+)?", raw)
    if not numbers:
        return None
    amount = max(float(number) for number in numbers)
    unit = raw.lower()
    if re.search(r"\b(?:ms|millisecond|milliseconds)\b", unit):
        amount /= 1000
    elif re.search(r"\b(?:min|minute|minutes)\b", unit):
        amount *= 60
    if not math.isfinite(amount) or amount <= 0 or amount > 30:
        return None
    return amount


def _memory_limit(value: Any) -> Optional[int]:
    raw = _text(value)
    if not raw:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)\s*([a-zA-Z]+)", raw)
    if not match:
        return None
    amount = float(match.group(1))
    unit = match.group(2).lower()
    if unit in {"b", "byte", "bytes"}:
        amount /= 1024
    elif unit in {"kb", "kib", "kilobyte", "kilobytes"}:
        pass
    elif unit in {"mb", "mib", "megabyte", "megabytes"}:
        amount *= 1024
    elif unit in {"gb", "gib", "gigabyte", "gigabytes"}:
        amount *= 1024 * 1024
    else:
        return None
    if not math.isfinite(amount) or amount <= 0:
        return None
    result = math.ceil(amount)
    return result if result <= 1048576 else None


def _valid_source_url(value: Any) -> Optional[str]:
    candidate = _text(value)
    if not candidate:
        return None
    parsed = urlparse(candidate)
    return candidate if parsed.scheme in {"http", "https"} and parsed.netloc else None


def analyze_record(record: dict[str, Any], record_index: int) -> RecordAnalysis:
    reasons: list[str] = []
    missing_metadata: list[str] = []
    question = _text(record.get("question"))
    title = _title(record, question)

    if not _text(record.get("name")):
        missing_metadata.append("title")
    if not title:
        reasons.append("missing valid title")
    if not question:
        reasons.append("missing problem statement")

    difficulty = _difficulty(record.get("difficulty"))
    if difficulty is None:
        reasons.append("unsupported or missing difficulty")

    raw_io: dict[str, Any] = {}
    if isinstance(record.get("input_output"), str):
        try:
            parsed_io = json.loads(record["input_output"])
            if isinstance(parsed_io, dict):
                raw_io = parsed_io
        except json.JSONDecodeError:
            pass
    elif isinstance(record.get("input_output"), dict):
        raw_io = record["input_output"]

    function_based = bool(_text(raw_io.get("fn_name")) or _text(record.get("starter_code")))
    function_based = function_based or any(pattern.search(question) for pattern in FUNCTION_MARKERS)
    if function_based:
        reasons.append("function-based execution requirement")

    if any(pattern.search(question) for pattern in INTERACTIVE_MARKERS):
        reasons.append("interactive execution requirement")
    if any(pattern.search(question) for pattern in CUSTOM_CHECKER_MARKERS):
        reasons.append("unsupported custom checker requirement")

    picture_value = _text(record.get("picture_num"))
    if picture_value.casefold() not in {"", "none", "null", "n/a", "0", "0.0"}:
        try:
            has_picture = float(picture_value) > 0
        except ValueError:
            has_picture = bool(picture_value)
        if has_picture:
            reasons.append("problem references unavailable images or diagrams")
    if re.search(r"\[(?:image|picture|diagram)\]", question, re.I):
        reasons.append("problem references unavailable images or diagrams")

    cases, missing_test_cases, testcase_reasons = _test_cases(record, question)
    reasons.extend(testcase_reasons)
    if missing_test_cases and not testcase_reasons:
        reasons.append("no valid test cases")

    constraints = _extract_section(question, "constraints")
    input_format = _extract_section(question, "input format")
    output_format = _extract_section(question, "output format")
    source_url = _valid_source_url(record.get("url"))
    time_limit = _time_limit(record.get("time_limit"))
    memory_limit = _memory_limit(record.get("memory_limit"))
    if _text(record.get("time_limit")) and time_limit is None:
        reasons.append("unsupported time limit metadata")
    if _text(record.get("memory_limit")) and memory_limit is None:
        reasons.append("unsupported memory limit metadata")
    tags: list[str] = []
    for field_name in ("raw_tags", "tags", "skill_types"):
        tags.extend(_parse_tags(record.get(field_name)))
    platform = _text(record.get("source"))
    if not platform:
        missing_metadata.append("source_platform")
    if platform:
        tags.append(f"source-platform:{platform}")
    tags.append(f"dataset:{DATASET_NAME}")
    tags = list(dict.fromkeys(tags))

    if not constraints:
        missing_metadata.append("constraints")
    if not input_format:
        missing_metadata.append("input_format")
    if not output_format:
        missing_metadata.append("output_format")
    if not source_url:
        missing_metadata.append("source_url")
    if not _text(record.get("time_limit")) or time_limit is None:
        missing_metadata.append("time_limit")
    if not _text(record.get("memory_limit")) or memory_limit is None:
        missing_metadata.append("memory_limit")
    if not any(
        _parse_tags(record.get(field_name))
        for field_name in ("raw_tags", "tags", "skill_types")
    ):
        missing_metadata.append("tags")

    problem = None
    compatible = not reasons
    original_id = _identity(record)
    if compatible and difficulty:
        problem = PreparedProblem(
            title=title,
            description=question,
            difficulty=difficulty,
            constraints=constraints,
            input_format=input_format,
            output_format=output_format,
            source_url=source_url,
            original_id=original_id,
            tags=tags,
            time_limit=time_limit or DEFAULT_TIME_LIMIT,
            memory_limit=memory_limit or DEFAULT_MEMORY_LIMIT,
            execution_mode="stdin",
            starter_code=None,
            test_cases=tuple(cases),
        )

    return RecordAnalysis(
        record_index=record_index,
        original_id=original_id,
        compatible=compatible,
        difficulty=difficulty,
        function_based=function_based,
        missing_test_cases=missing_test_cases,
        missing_metadata=missing_metadata,
        rejection_reasons=list(dict.fromkeys(reasons)),
        problem=problem,
    )


def analyze_dataset(dataset_dict: Any) -> DatasetAnalysis:
    records: list[RecordAnalysis] = []
    split_sizes: dict[str, int] = {}
    columns: dict[str, list[str]] = {}
    index = 0

    for split_name, dataset in dataset_dict.items():
        split_sizes[split_name] = len(dataset)
        columns[split_name] = list(dataset.column_names)
        for row in dataset:
            if not isinstance(row, dict):
                raise TypeError(f"Dataset row {index} is not a mapping.")
            analysis = analyze_record(row, index)
            records.append(analysis)
            index += 1

    seen: set[str] = set()
    for record in records:
        if record.original_id in seen:
            record.duplicate_in_dataset = True
        else:
            seen.add(record.original_id)
    return DatasetAnalysis(
        dataset_name=DATASET_NAME,
        splits=split_sizes,
        columns=columns,
        records=records,
    )


def _database_session():
    from ..database import SessionLocal

    return SessionLocal()


def database_duplicate_ids(session: Any, analysis: DatasetAnalysis) -> set[str]:
    from ..models import Problems

    original_ids = list(
        {
            item.original_id
            for item in analysis.records
            if item.compatible and not item.duplicate_in_dataset
        }
    )
    matches: set[str] = set()
    chunk_size = 500
    for start in range(0, len(original_ids), chunk_size):
        chunk = original_ids[start : start + chunk_size]
        rows = (
            session.query(Problems.original_id)
            .filter(
                Problems.source == SOURCE,
                Problems.original_id.in_(chunk),
            )
            .all()
        )
        matches.update(row[0] for row in rows)
    return matches


def select_imports(
    analysis: DatasetAnalysis,
    limit: int,
    database_duplicates: Optional[set[str]] = None,
) -> list[PreparedProblem]:
    if limit <= 0 or limit > MAX_IMPORT_LIMIT:
        raise ValueError(f"Import limit must be between 1 and {MAX_IMPORT_LIMIT}.")
    database_duplicates = database_duplicates or set()
    selected: list[PreparedProblem] = []
    selected_by_difficulty: Counter[str] = Counter()

    for difficulty, target in IMPORT_TARGETS.items():
        capacity = min(target, limit - len(selected))
        if capacity <= 0:
            break
        for record in analysis.records:
            if selected_by_difficulty[difficulty] >= capacity:
                break
            if (
                record.compatible
                and not record.duplicate_in_dataset
                and record.original_id not in database_duplicates
                and record.difficulty == difficulty
                and record.problem is not None
            ):
                selected.append(record.problem)
                selected_by_difficulty[difficulty] += 1
    return selected


def import_problems(
    session: Any,
    problems: Iterable[PreparedProblem],
    batch_size: int = 50,
) -> tuple[int, int]:
    from ..models import Problems, TestCases

    if batch_size <= 0:
        raise ValueError("Batch size must be greater than zero.")

    inserted = 0
    skipped = 0
    batch: list[PreparedProblem] = []
    seen: set[str] = set()

    def persist_batch(items: list[PreparedProblem]) -> tuple[int, int]:
        batch_inserted = 0
        batch_skipped = 0
        try:
            for item in items:
                exists = (
                    session.query(Problems.id)
                    .filter(
                        Problems.source == SOURCE,
                        Problems.original_id == item.original_id,
                    )
                    .first()
                )
                if exists:
                    batch_skipped += 1
                    continue
                problem = Problems(
                    title=item.title,
                    description=item.description,
                    difficulty=item.difficulty,
                    constraints=item.constraints,
                    input_format=item.input_format,
                    output_format=item.output_format,
                    source=SOURCE,
                    source_url=item.source_url,
                    original_id=item.original_id,
                    tags=item.tags,
                    time_limit=item.time_limit,
                    memory_limit=item.memory_limit,
                    execution_mode="stdin",
                    starter_code=None,
                )
                session.add(problem)
                session.flush()
                session.add_all(
                    [
                        TestCases(
                            problem_id=problem.id,
                            input_data=case.input_data,
                            expected_out=case.expected_out,
                            is_hidden=case.is_hidden,
                        )
                        for case in item.test_cases
                    ]
                )
                batch_inserted += 1
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            LOGGER.exception("TACO import batch failed; the entire batch was rolled back.")
            raise
        return batch_inserted, batch_skipped

    for item in problems:
        if item.original_id in seen:
            skipped += 1
            continue
        seen.add(item.original_id)
        batch.append(item)
        if len(batch) == batch_size:
            batch_inserted, batch_skipped = persist_batch(batch)
            inserted += batch_inserted
            skipped += batch_skipped
            batch = []

    if batch:
        batch_inserted, batch_skipped = persist_batch(batch)
        inserted += batch_inserted
        skipped += batch_skipped
    return inserted, skipped


def _load_dataset() -> Any:
    try:
        from datasets import load_dataset
    except ImportError as error:
        raise RuntimeError(
            "The importer requires the Hugging Face 'datasets' package. "
            "Install it with: python -m pip install datasets"
        ) from error
    return load_dataset(DATASET_NAME)


def _write_report(path: Optional[str], report: dict[str, Any]) -> None:
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if path:
        Path(path).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Analyze TACO_subset records. Database writes require the explicit "
            "--import flag; no import happens in analyze/dry-run mode."
        )
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--analyze", action="store_true", help="Analyze without database access.")
    modes.add_argument("--dry-run", action="store_true", help="Check eligible rows and DB duplicates without writing.")
    modes.add_argument("--import", dest="do_import", action="store_true", help="Import selected rows into the database.")
    parser.add_argument("--limit", type=int, help=f"Maximum import count (1-{MAX_IMPORT_LIMIT}).")
    parser.add_argument("--batch-size", type=int, default=50, help="Rows per database transaction.")
    parser.add_argument("--report-json", help="Also write the complete report to this JSON file.")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    parser = _parser()
    args = parser.parse_args(argv)
    if args.batch_size <= 0:
        parser.error("--batch-size must be greater than zero.")
    if args.do_import and args.limit is None:
        parser.error("--import requires --limit so the import size is explicit.")
    if args.limit is not None and not 1 <= args.limit <= MAX_IMPORT_LIMIT:
        parser.error(f"--limit must be between 1 and {MAX_IMPORT_LIMIT}.")

    try:
        dataset_dict = _load_dataset()
        analysis = analyze_dataset(dataset_dict)
        duplicate_ids: set[str] = set()
        if args.dry_run or args.do_import:
            session = _database_session()
            try:
                duplicate_ids = database_duplicate_ids(session, analysis)
                if args.do_import:
                    selected = select_imports(analysis, args.limit, duplicate_ids)
                    inserted, skipped = import_problems(
                        session,
                        selected,
                        batch_size=args.batch_size,
                    )
                else:
                    inserted = 0
                    skipped = 0
            finally:
                session.close()
        else:
            inserted = 0
            skipped = 0

        report = analysis.summary(duplicate_ids)
        report["mode"] = "import" if args.do_import else ("dry-run" if args.dry_run else "analyze")
        report["requested_import_limit"] = args.limit
        report["selected_for_import"] = (
            len(select_imports(analysis, args.limit, duplicate_ids))
            if args.limit is not None
            else 0
        )
        report["inserted_problems"] = inserted
        report["skipped_duplicates_during_import"] = skipped
        _write_report(args.report_json, report)
        return 0
    except Exception:
        LOGGER.exception("TACO analysis/import failed.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
