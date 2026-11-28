from datetime import time

import pytest
from hypothesis import given, settings, strategies as st

from app.models.krs import KRS, KRSStatus
from app.services.krs_state import InvalidStateTransitionError, transition
from app.validators.krs_validators import (
    CourseScheduleItem,
    SKSValidator,
    ValidationContext,
    build_chain,
)


def _mk(
    kode: str,
    sks: int = 3,
    hari: str = "Senin",
    mulai: tuple[int, int] = (8, 0),
    selesai: tuple[int, int] = (10, 0),
) -> CourseScheduleItem:
    return CourseScheduleItem(
        kode_mk=kode,
        nama_mk=f"Mata Kuliah {kode}",
        sks=sks,
        hari=hari,
        jam_mulai=time(*mulai),
        jam_selesai=time(*selesai),
    )


def test_state_machine_transitions() -> None:
    krs = KRS(nim="2025001-0001", semester=2, tahun_akademik="2026/2027", status=KRSStatus.DRAFT.value)

    # 7. KRS tidak bisa langsung APPROVED dari DRAFT
    with pytest.raises(InvalidStateTransitionError):
        transition(krs, KRSStatus.APPROVED)

    # DRAFT -> SUBMITTED
    transition(krs, KRSStatus.SUBMITTED)
    assert krs.status == KRSStatus.SUBMITTED.value

    # SUBMITTED -> REVISION -> SUBMITTED -> APPROVED
    transition(krs, KRSStatus.REVISION)
    assert krs.status == KRSStatus.REVISION.value

    transition(krs, KRSStatus.SUBMITTED)
    assert krs.status == KRSStatus.SUBMITTED.value

    transition(krs, KRSStatus.APPROVED)
    assert krs.status == KRSStatus.APPROVED.value

    # Tidak boleh mengubah KRS APPROVED secara sembarangan
    with pytest.raises(InvalidStateTransitionError):
        transition(krs, KRSStatus.DRAFT)


def test_chain_validators_unit() -> None:
    chain = build_chain()

    # DuplicateValidator
    dup_res = chain.validate(
        ValidationContext(
            nim="2025001-0001",
            semester=2,
            tahun_akademik="2026/2027",
            existing_courses=[_mk("IF201", sks=3)],
            candidate_course=_mk("IF201", sks=3),
        )
    )
    assert not dup_res.valid
    assert dup_res.failed_validator == "DuplicateValidator"

    # SKSValidator (> 24 SKS)
    sks_res = chain.validate(
        ValidationContext(
            nim="2025001-0001",
            semester=2,
            tahun_akademik="2026/2027",
            existing_courses=[
                _mk(f"IF20{i}", sks=4, hari=["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"][i])
                for i in range(6)
            ],
            candidate_course=_mk("IF299", sks=1, hari="Senin", mulai=(13, 0), selesai=(14, 0)),
        )
    )
    assert not sks_res.valid
    assert sks_res.failed_validator == "SKSValidator"

    # ConflictValidator (irisan jadwal di hari yang sama)
    conflict_res = chain.validate(
        ValidationContext(
            nim="2025001-0001",
            semester=2,
            tahun_akademik="2026/2027",
            existing_courses=[_mk("IF203", sks=3, hari="Rabu", mulai=(10, 0), selesai=(12, 30))],
            candidate_course=_mk("IF204", sks=3, hari="Rabu", mulai=(11, 0), selesai=(13, 30)),
        )
    )
    assert not conflict_res.valid
    assert conflict_res.failed_validator == "ConflictValidator"


course_list_strategy = st.lists(
    st.builds(
        lambda idx, sks: CourseScheduleItem(
            kode_mk=f"MK{idx:03d}",
            nama_mk=f"Course {idx}",
            sks=sks,
            hari="Senin",
            jam_mulai=time(8, 0),
            jam_selesai=time(9, 0),
        ),
        idx=st.integers(min_value=1, max_value=999),
        sks=st.integers(min_value=1, max_value=4),
    ),
    min_size=1,
    max_size=15,
)


@settings(max_examples=1000)
@given(courses=course_list_strategy)
def test_total_sks_never_exceeds_limit_hypothesis(courses: list[CourseScheduleItem]) -> None:
    """
    Property-Based Testing (Minimal 1.000 contoh):
    Simulasi penambahan daftar mata kuliah berurutan dengan SKS 1-4 menggunakan SKSValidator.
    Property invariant: Total SKS yang diterima ke dalam KRS tidak pernah melebihi 24 SKS.
    """
    validator = SKSValidator()
    accepted_courses: list[CourseScheduleItem] = []

    for candidate in courses:
        res = validator.validate(
            ValidationContext(
                nim="2025001-0001",
                semester=2,
                tahun_akademik="2026/2027",
                existing_courses=accepted_courses,
                candidate_course=candidate,
            )
        )
        current_total = sum(c.sks for c in accepted_courses)
        if current_total + candidate.sks <= 24:
            assert res.valid is True
            accepted_courses.append(candidate)
        else:
            assert res.valid is False

        assert sum(c.sks for c in accepted_courses) <= 24
