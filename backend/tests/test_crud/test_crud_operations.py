"""Direct CRUD layer tests covering pagination, filtering, partial updates, rollbacks, and constraints."""

from datetime import datetime, timezone
import os
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import (
    BusinessRuleError,
    ConflictError,
    InvalidCursorError,
    NotFoundError,
    StaleVersionError,
)
from app.crud import (
    audit as audit_crud,
    beneficiary as beneficiary_crud,
    donation as donation_crud,
    geography as geo_crud,
    identity as identity_crud,
    inventory as inventory_crud,
    offline as offline_crud,
    organization as org_crud,
    volunteer as volunteer_crud,
)
from app.crud.base import apply_update, transaction
from app.models import MessageEvent, Organization, Region
from app.models.enums import (
    BeneficiaryType,
    ItemCategory,
    MessageDisposition,
    MessageKind,
    OrganizationType,
    StockLocationType,
)
from app.schemas import (
    BeneficiaryCreate,
    BeneficiaryUpdate,
    CollectionPointCreate,
    ItemCreate,
    OrganizationCreate,
    OrganizationUpdate,
    RegionCreate,
    RegionUpdate,
    RoleCreate,
    SkillCreate,
    StockLocationCreate,
)
from tests.factories import (
    make_region,
    make_sos_request_with_event,
    make_user,
    make_verified_org,
)


def test_crud_pagination_filtering_and_cursor_validation(db_session: Session) -> None:
    created = [
        geo_crud.create_region(
            db_session,
            RegionCreate(name=f"Zone {i}", code=f"Z-{i}", level_type="zone"),
        )
        for i in range(5)
    ]
    geo_crud.create_region(
        db_session,
        RegionCreate(name="Other Level", code="OL-1", level_type="district"),
    )

    page1, cursor1 = geo_crud.list_regions(db_session, level_type="zone", limit=2)
    assert len(page1) == 2
    assert cursor1 is not None

    page2, cursor2 = geo_crud.list_regions(
        db_session, level_type="zone", cursor=cursor1, limit=2
    )
    assert len(page2) == 2
    assert cursor2 is not None

    page3, cursor3 = geo_crud.list_regions(
        db_session, level_type="zone", cursor=cursor2, limit=2
    )
    assert len(page3) == 1
    assert cursor3 is None

    collected_ids = {r.id for r in [*page1, *page2, *page3]}
    assert collected_ids == {r.id for r in created}

    # Empty & malformed cursors rejected
    with pytest.raises(InvalidCursorError):
        geo_crud.list_regions(db_session, cursor="")
    with pytest.raises(InvalidCursorError):
        geo_crud.list_regions(db_session, cursor="@@@=")
    with pytest.raises(InvalidCursorError):
        geo_crud.list_regions(db_session, cursor="YWJj")  # 'abc' is not a UUID

    # Regression: LargeBinary PK cursor on MessageEvent rejects wrong hex length
    sos, _ = make_sos_request_with_event(db_session)
    now = datetime.now(timezone.utc)
    for rev in (2, 3):
        db_session.add(
            MessageEvent(
                event_id=os.urandom(16),
                sos_request_uuid=sos.id,
                request_id=sos.request_id,
                kind=MessageKind.UPDATE,
                revision=rev,
                digest=os.urandom(32),
                priority=1,
                issued_at=now,
                ttl_seconds=3600,
                hop_limit=4,
                signer_bytes=os.urandom(32),
                raw_packet=b"pkt",
                disposition=MessageDisposition.ACCEPTED,
            )
        )
    db_session.commit()

    ev_p1, ev_cursor = offline_crud.list_sos_events(db_session, sos.id, limit=2)
    assert len(ev_p1) == 2
    assert ev_cursor is not None
    ev_p2, ev_cursor2 = offline_crud.list_sos_events(db_session, sos.id, cursor=ev_cursor, limit=2)
    assert len(ev_p2) == 1
    assert ev_cursor2 is None

    import base64

    bad_bin_cursor = base64.urlsafe_b64encode(b"abcd").rstrip(b"=").decode("ascii")  # 2 bytes != 16
    with pytest.raises(InvalidCursorError):
        offline_crud.list_sos_events(db_session, sos.id, cursor=bad_bin_cursor)


def test_crud_partial_update_version_null_guard_and_rollback(db_session: Session) -> None:
    org = org_crud.create_organization(
        db_session,
        OrganizationCreate(
            name="Org Alpha",
            slug="org-alpha",
            organization_type=OrganizationType.NGO,
            description="Keep this description",
        ),
    )

    # Partial update preserves untouched fields and bumps row_version
    updated = org_crud.update_organization(
        db_session,
        org.id,
        OrganizationUpdate(expected_version=1, name="Org Alpha Renamed"),
    )
    assert updated.name == "Org Alpha Renamed"
    assert updated.description == "Keep this description"
    assert updated.row_version == 2

    # Stale expected_version -> 409 StaleVersionError
    with pytest.raises(StaleVersionError):
        org_crud.update_organization(
            db_session,
            org.id,
            OrganizationUpdate(expected_version=1, name="Stale"),
        )

    # Explicit None on non-nullable column -> 422 BusinessRuleError (NULL_NOT_ALLOWED)
    with pytest.raises(BusinessRuleError) as exc_info:
        apply_update(updated, {"name": None})
    assert exc_info.value.code == "NULL_NOT_ALLOWED"

    # Nonexistent ID -> 404 NotFoundError
    with pytest.raises(NotFoundError):
        org_crud.get_organization(db_session, uuid.uuid4())

    # Duplicate slug -> 409 ConflictError and rollback leaves session clean
    with pytest.raises(ConflictError):
        org_crud.create_organization(
            db_session,
            OrganizationCreate(
                name="Org Duplicate",
                slug="org-alpha",
                organization_type=OrganizationType.MEDICAL,
            ),
        )
    assert len(db_session.scalars(select(Organization)).all()) == 1

    # Transaction rollback on mid-transaction failure
    with pytest.raises(RuntimeError):
        with transaction(db_session):
            db_session.add(Region(name="Uncommitted", code="UNC-1", level_type="sector"))
            db_session.flush()
            raise RuntimeError("Simulated mid-tx error")
    assert db_session.scalars(select(Region).where(Region.code == "UNC-1")).first() is None


def test_crud_deletes_verified_org_and_hierarchy_cycle_guards(db_session: Session) -> None:
    # Permitted delete on unreferenced Role/Skill/Item/Region vs 409 when referenced
    role = identity_crud.create_role(db_session, RoleCreate(name="temp_role"))
    identity_crud.delete_role(db_session, role.id)
    with pytest.raises(NotFoundError):
        identity_crud.get_role(db_session, role.id)

    skill = volunteer_crud.create_skill(db_session, SkillCreate(code="sk1", name="Skill 1"))
    volunteer_crud.delete_skill(db_session, skill.id)

    item = inventory_crud.create_item(
        db_session,
        ItemCreate(name="Temp Item", category=ItemCategory.WATER, canonical_unit="L"),
    )
    inventory_crud.delete_item(db_session, item.id)

    # Unverified org cannot own StockLocation or CollectionPoint (regression test)
    region = make_region(db_session)
    unverified_org = make_verified_org(db_session, region=region, verified=False)
    db_session.commit()

    with pytest.raises(BusinessRuleError) as exc_loc:
        inventory_crud.create_stock_location(
            db_session,
            StockLocationCreate(
                name="Blocked Warehouse",
                organization_id=unverified_org.id,
                region_id=region.id,
                location_type=StockLocationType.WAREHOUSE,
            ),
        )
    assert exc_loc.value.code == "ORG_NOT_VERIFIED"

    with pytest.raises(BusinessRuleError) as exc_cp:
        donation_crud.create_collection_point(
            db_session,
            CollectionPointCreate(
                name="Blocked CP",
                organization_id=unverified_org.id,
                region_id=region.id,
            ),
        )
    assert exc_cp.value.code == "ORG_NOT_VERIFIED"

    # Region hierarchy cycle rejection (regression test)
    r1 = geo_crud.create_region(db_session, RegionCreate(name="R1", level_type="province"))
    r2 = geo_crud.create_region(
        db_session, RegionCreate(name="R2", level_type="district", parent_id=r1.id)
    )
    with pytest.raises(BusinessRuleError) as exc_cyc:
        geo_crud.update_region(db_session, r1.id, RegionUpdate(parent_id=r2.id))
    assert exc_cyc.value.code == "CYCLIC_REGION_HIERARCHY"

    # Referenced parent region cannot be deleted (409)
    with pytest.raises(ConflictError):
        geo_crud.delete_region(db_session, r1.id)

    # Beneficiary household validation & normalization (regression test)
    ind = beneficiary_crud.create_beneficiary(
        db_session,
        BeneficiaryCreate(
            beneficiary_type=BeneficiaryType.INDIVIDUAL,
            full_name="  Fatima   Zahra ",
            contact_phone="+213-555-123-456",
            region_id=r1.id,
        ),
    )
    assert ind.normalized_name == "fatima zahra"
    assert ind.normalized_phone == "213555123456"

    with pytest.raises(BusinessRuleError) as exc_hh:
        beneficiary_crud.create_beneficiary(
            db_session,
            BeneficiaryCreate(
                beneficiary_type=BeneficiaryType.INDIVIDUAL,
                household_id=ind.id,  # individual cannot be referenced as household
            ),
        )
    assert exc_hh.value.code == "INVALID_HOUSEHOLD_TYPE"

    hh = beneficiary_crud.create_beneficiary(
        db_session,
        BeneficiaryCreate(beneficiary_type=BeneficiaryType.HOUSEHOLD, region_id=r1.id),
    )
    ind_updated = beneficiary_crud.update_beneficiary(
        db_session,
        ind.id,
        BeneficiaryUpdate(expected_version=1, household_id=hh.id),
    )
    assert ind_updated.household_id == hh.id

    # User + role assignment check + audit read check
    u = make_user(db_session)
    r_keep = identity_crud.create_role(db_session, RoleCreate(name="verifier"))
    identity_crud.assign_user_role(db_session, u.id, r_keep.id)
    with pytest.raises(ConflictError):
        identity_crud.delete_role(db_session, r_keep.id)
    identity_crud.remove_user_role(db_session, u.id, r_keep.id)
    assert identity_crud.list_user_roles(db_session, u.id) == []
    assert audit_crud.list_audit_events(db_session)[0] == []
