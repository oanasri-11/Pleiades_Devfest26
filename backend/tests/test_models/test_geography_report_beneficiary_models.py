"""Model and constraint tests for Geography, Report, and Beneficiary domains."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Assessment,
    Beneficiary,
    IdentityLink,
    Incident,
    Region,
    Report,
    ReportIncidentLink,
)
from app.models.enums import (
    BeneficiaryType,
    IdentityLinkType,
    IncidentSeverity,
    IncidentStatus,
    NeedCategory,
    NeedPriority,
    ObserverType,
    ReportSourceType,
    VerificationStatus,
)
from tests.factories import (
    make_incident,
    make_region,
    make_sos_request_with_event,
    make_user,
    make_verified_org,
)


def test_region_incident_and_assessment_models(db_session: Session) -> None:
    parent = make_region(db_session, name="Province")
    child = Region(name="District", code="DIST-1", level_type="district", parent_id=parent.id)
    db_session.add(child)
    db_session.commit()

    assert child.parent.id == parent.id
    db_session.refresh(parent)
    assert [c.id for c in parent.children] == [child.id]

    # Deleting parent region with child is blocked (RESTRICT)
    db_session.delete(parent)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    inc = make_incident(db_session, child)
    db_session.commit()
    assert inc.status == IncidentStatus.ACTIVE
    assert inc.severity == IncidentSeverity.HIGH

    # Assessment denominator check (>= 0)
    bad_ass = Assessment(
        incident_id=inc.id,
        region_id=child.id,
        population_denominator=-5,
        observer_type=ObserverType.USER,
        observed_at=datetime.now(timezone.utc),
        summary="Negative denominator",
    )
    db_session.add(bad_ass)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    ass = Assessment(
        incident_id=inc.id,
        region_id=child.id,
        population_denominator=250,
        observer_type=ObserverType.USER,
        observed_at=datetime.now(timezone.utc),
        summary="Valid coverage assessment",
        latitude=Decimal("36.753800"),
        longitude=Decimal("3.058800"),
    )
    db_session.add(ass)
    db_session.commit()
    assert ass.verification_status == VerificationStatus.REPORTED


def test_report_one_per_sos_and_relink_history(db_session: Session) -> None:
    region = make_region(db_session)
    inc1 = make_incident(db_session, region, title="Inc 1")
    inc2 = make_incident(db_session, region, title="Inc 2")
    sos, _ = make_sos_request_with_event(db_session, incident=inc1, region=region)
    user = make_user(db_session)
    now = datetime.now(timezone.utc)

    r1 = Report(
        incident_id=inc1.id,
        region_id=region.id,
        sos_request_id=sos.id,
        source_type=ReportSourceType.OFFLINE_SOS,
        submitted_by_user_id=user.id,
        reported_category=NeedCategory.WATER,
        reported_urgency=NeedPriority.CRITICAL,
        reported_quantity=50,
        observed_at=now,
    )
    db_session.add(r1)
    db_session.commit()

    # One report per SOSRequest enforced by unique constraint on sos_request_id
    r_dup = Report(
        incident_id=inc1.id,
        region_id=region.id,
        sos_request_id=sos.id,
        source_type=ReportSourceType.OFFLINE_SOS,
        reported_category=NeedCategory.WATER,
        reported_urgency=NeedPriority.CRITICAL,
        observed_at=now,
    )
    db_session.add(r_dup)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    link = ReportIncidentLink(
        report_id=r1.id,
        previous_incident_id=inc1.id,
        new_incident_id=inc2.id,
        linked_by_id=user.id,
        reason="Merged into primary incident",
    )
    db_session.add(link)
    db_session.commit()
    db_session.refresh(r1)
    assert r1.sos_request.id == sos.id
    assert len(r1.incident_links) == 1


def test_beneficiary_no_name_uniqueness_and_identity_link_constraints(db_session: Session) -> None:
    region = make_region(db_session)
    org = make_verified_org(db_session, region=region)
    # Intentionally allows duplicate names and coordinates
    b1 = Beneficiary(
        beneficiary_type=BeneficiaryType.INDIVIDUAL,
        full_name="Amine Benali",
        normalized_name="amine benali",
        region_id=region.id,
        organization_id=org.id,
        qr_reference="QR-001",
    )
    b2 = Beneficiary(
        beneficiary_type=BeneficiaryType.INDIVIDUAL,
        full_name="Amine Benali",
        normalized_name="amine benali",
        region_id=region.id,
        organization_id=org.id,
    )
    db_session.add_all([b1, b2])
    db_session.commit()

    # RESTRICT protects Beneficiary.organization_id
    db_session.delete(org)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Self-link rejected
    self_link = IdentityLink(
        source_beneficiary_id=b1.id,
        target_beneficiary_id=b1.id,
        link_type=IdentityLinkType.CANDIDATE,
        reason="Invalid self link",
    )
    db_session.add(self_link)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Reversal without reverses_link_id rejected
    bad_rev = IdentityLink(
        source_beneficiary_id=b1.id,
        target_beneficiary_id=b2.id,
        link_type=IdentityLinkType.REVERSAL,
        reason="Missing target",
    )
    db_session.add(bad_rev)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    link = IdentityLink(
        source_beneficiary_id=b1.id,
        target_beneficiary_id=b2.id,
        link_type=IdentityLinkType.LINK,
        effective_beneficiary_id=b1.id,
        reason="Confirmed duplicate",
    )
    db_session.add(link)
    db_session.commit()

    rev = IdentityLink(
        source_beneficiary_id=b1.id,
        target_beneficiary_id=b2.id,
        link_type=IdentityLinkType.REVERSAL,
        reverses_link_id=link.id,
        reason="Distinct individuals",
    )
    db_session.add(rev)
    db_session.commit()
    assert rev.reverses_link.id == link.id
