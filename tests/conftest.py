from collections.abc import Callable
from pathlib import Path

import pytest

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "sample_messages"


def _load(name: str) -> str:
    return (SAMPLES_DIR / name).read_text(encoding="utf-8")


@pytest.fixture
def s12_raw() -> str:
    return _load("01_s12_new.hl7")


@pytest.fixture
def s14_raw() -> str:
    return _load("02_s14_modify.hl7")


@pytest.fixture
def s15_raw() -> str:
    return _load("03_s15_cancel.hl7")


@pytest.fixture
def remove_segment() -> Callable[[str, str], str]:
    def _remove(raw: str, segment_id: str) -> str:
        return "\n".join(line for line in raw.splitlines() if not line.startswith(segment_id))

    return _remove
