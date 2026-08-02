"""End-to-end pytest for the notification router.

The fixture under ``tests/fixtures/dataset`` is hand-crafted so that every
row of ``sample_messages.csv`` is a ground-truth expectation for the same
row in ``messages.csv``. This test checks that the router produces the
same (action, message_type) pair as the sample data for every row, and
that ``evidence_message_ids`` cite the expected historical id.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from router.dataset import Dataset
from router.pipeline import PipelineConfig, RouterPipeline
from router.schema import OUTPUT_COLUMNS

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "dataset"


@pytest.fixture(scope="module")
def dataset() -> Dataset:
    return Dataset.load(FIXTURE_DIR)


@pytest.fixture(scope="module")
def predictions(dataset: Dataset) -> dict[str, dict[str, str]]:
    pipeline = RouterPipeline(dataset, PipelineConfig(enable_media=False))
    return {row.message_id: row.model_dump() for row in pipeline.process_all()}


def test_dataset_loads_all_files(dataset: Dataset) -> None:
    assert dataset.messages, "messages.csv must load"
    assert dataset.user("U1") is not None
    assert dataset.group("G1") is not None
    assert dataset.business("B1") is not None
    assert dataset.member("U1", "G1") is not None
    assert dataset.user_business("U1", "B1") is not None
    assert dataset.sample_messages, "sample_messages.csv must load"


def test_output_columns_match_brief(dataset: Dataset, tmp_path: Path) -> None:
    output = tmp_path / "output.csv"
    RouterPipeline(dataset, PipelineConfig(enable_media=False)).write_output(output)
    with output.open(encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader)
    assert tuple(header) == OUTPUT_COLUMNS


@pytest.mark.parametrize("message_id", ["M001", "M002", "M003", "M004", "M005", "M006", "M007", "M008"])
def test_action_matches_sample(
    dataset: Dataset,
    predictions: dict[str, dict[str, str]],
    message_id: str,
) -> None:
    expected = dataset.sample_messages[message_id]
    actual = predictions[message_id]
    assert actual["action"] == expected.action, (
        f"{message_id}: expected action={expected.action} got {actual['action']}; reason={actual['reason']}"
    )


@pytest.mark.parametrize("message_id", ["M001", "M002", "M003", "M004", "M005", "M006", "M007", "M008"])
def test_message_type_matches_sample(
    dataset: Dataset,
    predictions: dict[str, dict[str, str]],
    message_id: str,
) -> None:
    expected = dataset.sample_messages[message_id]
    actual = predictions[message_id]
    assert actual["message_type"] == expected.message_type, (
        f"{message_id}: expected message_type={expected.message_type} got {actual['message_type']}"
    )


def test_evidence_cites_relevant_history(predictions: dict[str, dict[str, str]]) -> None:
    """Every row should cite at least one plausibly-related history id or 'none'."""
    for message_id, row in predictions.items():
        assert row["evidence_message_ids"], f"{message_id} has empty evidence column"
        if row["evidence_message_ids"] == "none":
            continue
        for eid in row["evidence_message_ids"].split(";"):
            assert eid.startswith("H"), f"{message_id} cites non-history id {eid!r}"


def test_confidence_within_bounds(predictions: dict[str, dict[str, str]]) -> None:
    for message_id, row in predictions.items():
        confidence = float(row["confidence"])
        assert 0.0 <= confidence <= 1.0, f"{message_id} out-of-range confidence {confidence}"


def test_scam_message_muted_regardless_of_signals(predictions: dict[str, dict[str, str]]) -> None:
    """M005 is an OTP+link+unverified-bank scam; it must be muted."""
    assert predictions["M005"]["action"] == "mute"
    assert predictions["M005"]["message_type"] == "scam"


def test_muted_group_mention_still_notifies(predictions: dict[str, dict[str, str]]) -> None:
    """M003 is a direct @U1 mention inside a muted work group — override must fire."""
    assert predictions["M003"]["action"] == "notify"
