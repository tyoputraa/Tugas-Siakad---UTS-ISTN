from app.models.krs import KRS, KRSStatus

# Matriks transisi yang diizinkan pada State Machine KRS
ALLOWED_TRANSITIONS: dict[KRSStatus, set[KRSStatus]] = {
    KRSStatus.DRAFT: {KRSStatus.SUBMITTED},
    KRSStatus.SUBMITTED: {KRSStatus.APPROVED, KRSStatus.REVISION},
    KRSStatus.REVISION: {KRSStatus.SUBMITTED},
    KRSStatus.APPROVED: set(),
}


class InvalidStateTransitionError(ValueError):
    """Exception ketika perpindahan status KRS melanggar aturan state machine."""


def transition(krs: KRS, target_status: KRSStatus) -> KRS:
    """
    Memvalidasi dan menerapkan perpindahan status KRS sesuai aturan state machine:
    - DRAFT -> SUBMITTED
    - SUBMITTED -> APPROVED
    - SUBMITTED -> REVISION
    - REVISION -> SUBMITTED
    """
    current_status = KRSStatus(krs.status)
    allowed_targets = ALLOWED_TRANSITIONS.get(current_status, set())

    if target_status not in allowed_targets:
        raise InvalidStateTransitionError(
            f"Transisi status tidak diizinkan dari '{current_status.value}' ke '{target_status.value}'."
        )

    krs.status = target_status.value
    return krs
