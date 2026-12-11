"""Mission lifecycle, allocation, candidate matching, assignment offering, and delivery submission routes."""

import uuid

from fastapi import APIRouter, status
from sqlalchemy import or_

from app.core.authz import (
    ORG_CASE_READ_ROLES,
    ORG_OPS_WRITE_ROLES,
    ORG_STOCK_WRITE_ROLES,
    ORG_VOLUNTEER_ROLES,
    AuthContext,
)
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import geography as geo_crud
from app.crud import inventory as inventory_crud
from app.crud import mission as mission_crud
from app.crud import need as need_crud
from app.crud import volunteer as volunteer_crud
from app.models.enums import AssignmentStatus, MissionStatus, MissionType, AllocationStatus, ScopeResourceType
from app.models.mission import Mission
from app.routes.deps import CurrentAuth, DBSession, IdempotencyKey, Pagination, build_page
from app.schemas.common import Page
from app.schemas.delivery import DeliveryCreate, DeliveryRead
from app.schemas.inventory import (
    AllocationCreate,
    AllocationCustodyDisposition,
    AllocationQuantityAction,
    AllocationRead,
)
from app.schemas.mission import (
    MissionActionRequest,
    MissionCandidateRead,
    MissionCreate,
    MissionRead,
    MissionUpdate,
)
from app.schemas.volunteer import AssignmentCreate, AssignmentRead
from app.services import deliveries as delivery_service
from app.services import idempotency as idempotency_service
from app.services import inventory as inventory_service
from app.services import missions as mission_service
from app.services import volunteers as volunteer_service

router = APIRouter(tags=["missions"])


def _mission_scope_filter(auth: AuthContext):
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    grant_mission_ids = auth.grant_ids(ScopeResourceType.MISSION) | auth.assigned_mission_ids
    grant_inc_ids = auth.grant_ids(ScopeResourceType.INCIDENT)
    grant_reg_ids = auth.granted_regions()
    clauses = []
    if org_ids:
        clauses.append(Mission.organization_id.in_(org_ids))
    if grant_mission_ids:
        clauses.append(Mission.id.in_(grant_mission_ids))
    if grant_inc_ids:
        clauses.append(Mission.incident_id.in_(grant_inc_ids))
    if grant_reg_ids:
        clauses.append(Mission.region_id.in_(grant_reg_ids))
    return or_(*clauses) if clauses else Mission.id.is_(None)


@router.post("/missions", response_model=MissionRead, status_code=status.HTTP_201_CREATED)
def create_mission(
    payload: MissionCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.resolve_target_organization_id(
        payload.organization_id,
        roles=ORG_OPS_WRITE_ROLES,
        region_id=payload.region_id,
    )
    inc = geo_crud.get_incident(db, payload.incident_id)
    if not auth.can_read_incident(inc):
        raise NotFoundError("Incident")
    return idempotency_service.execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /missions",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=MissionRead,
        fn=lambda: mission_crud.create_mission(db, payload),
    )


@router.get("/missions", response_model=Page[MissionRead])
def list_missions(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    incident_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    mission_type: MissionType | None = None,
    mission_status: MissionStatus | None = None,
) -> Page[MissionRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES | ORG_VOLUNTEER_ROLES,
        grant_types=(
            ScopeResourceType.ORGANIZATION,
            ScopeResourceType.INCIDENT,
            ScopeResourceType.MISSION,
            ScopeResourceType.REGION,
        ),
    )
    auth.validate_org_query_filter(organization_id, roles=ORG_CASE_READ_ROLES)
    items, next_cursor = mission_crud.list_missions(
        db,
        incident_id=incident_id,
        organization_id=organization_id,
        region_id=region_id,
        mission_type=mission_type,
        status=mission_status,
        extra_filter=_mission_scope_filter(auth),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, MissionRead)


@router.get("/missions/{mission_id}", response_model=MissionRead)
def get_mission(mission_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> MissionRead:
    mission = mission_crud.get_mission(db, mission_id)
    if not auth.can_read_mission(db, mission):
        raise NotFoundError("Mission")
    return MissionRead.model_validate(mission)


@router.patch("/missions/{mission_id}", response_model=MissionRead)
def update_mission(
    mission_id: uuid.UUID,
    payload: MissionUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    mission = mission_crud.get_mission(db, mission_id)
    if not auth.can_read_mission(db, mission):
        raise NotFoundError("Mission")
    if not auth.can_write_mission(mission):
        raise ForbiddenError("Operational write permission required to update missions")
    return idempotency_service.execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /missions/{id}",
        idempotency_key=idempotency_key,
        request_payload={
            "mission_id": str(mission_id),
            **payload.model_dump(mode="json", exclude_unset=True),
        },
        status_code=status.HTTP_200_OK,
        response_model=MissionRead,
        fn=lambda: mission_crud.update_mission(db, mission_id, payload),
    )


@router.post("/missions/{mission_id}/actions", response_model=MissionRead)
def mission_action(
    mission_id: uuid.UUID,
    payload: MissionActionRequest,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    mission = mission_crud.get_mission(db, mission_id)
    if not auth.can_read_mission(db, mission):
        raise NotFoundError("Mission")
    if not auth.can_write_mission(mission):
        raise ForbiddenError("Operational write permission required for mission actions")
    return idempotency_service.execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /missions/{id}/actions",
        idempotency_key=idempotency_key,
        request_payload={"mission_id": str(mission_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=MissionRead,
        fn=lambda: mission_service.perform_mission_action(db, mission_id, payload),
    )


@router.post(
    "/missions/{mission_id}/allocations",
    response_model=AllocationRead,
    status_code=status.HTTP_201_CREATED,
)
def reserve_allocation(
    mission_id: uuid.UUID,
    payload: AllocationCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    mission = mission_crud.get_mission(db, mission_id)
    if not auth.can_read_mission(db, mission):
        raise NotFoundError("Mission")
    if not auth.can_write_mission(mission):
        raise ForbiddenError("Mission write permission required to reserve allocations")

    need = need_crud.get_need(db, payload.need_id)
    if not auth.can_read_need(db, need):
        raise NotFoundError("Need")

    bal = inventory_crud.get_lot_balance(db, payload.lot_balance_id)
    loc = inventory_crud.get_stock_location(db, bal.location_id)
    if not auth.can_read_stock_location(loc):
        raise NotFoundError("LotBalance")
    if not auth.can_manage_stock_location(loc):
        raise ForbiddenError("Stock owner authorization required to reserve inventory for a mission")

    return idempotency_service.execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /missions/{id}/allocations",
        idempotency_key=idempotency_key,
        request_payload={"mission_id": str(mission_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_201_CREATED,
        response_model=AllocationRead,
        fn=lambda: inventory_service.reserve_allocation(
            db, mission_id, payload, allocated_by_id=auth.user.id
        ),
    )


@router.get("/missions/{mission_id}/allocations", response_model=Page[AllocationRead])
def list_mission_allocations(
    mission_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    allocation_status: AllocationStatus | None = None,
) -> Page[AllocationRead]:
    mission = mission_crud.get_mission(db, mission_id)
    if not auth.can_read_mission(db, mission):
        raise NotFoundError("Mission")
    items, next_cursor = inventory_crud.list_allocations(
        db,
        mission_id=mission_id,
        status=allocation_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, AllocationRead)


@router.get("/allocations/{allocation_id}", response_model=AllocationRead)
def get_allocation(allocation_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> AllocationRead:
    alloc = inventory_crud.get_allocation(db, allocation_id)
    mission = mission_crud.get_mission(db, alloc.mission_id)
    bal = inventory_crud.get_lot_balance(db, alloc.lot_balance_id)
    if not (auth.can_read_mission(db, mission) or auth.can_read_lot_balance(db, bal)):
        raise NotFoundError("Allocation")
    return AllocationRead.model_validate(alloc)


def _authorize_allocation_stock_mutation(db, auth: AuthContext, allocation_id: uuid.UUID) -> None:
    alloc = inventory_crud.get_allocation(db, allocation_id)
    mission = mission_crud.get_mission(db, alloc.mission_id)
    bal = inventory_crud.get_lot_balance(db, alloc.lot_balance_id)
    if not (auth.can_read_mission(db, mission) or auth.can_read_lot_balance(db, bal)):
        raise NotFoundError("Allocation")
    if not (auth.can_manage_lot_balance(db, bal) or auth.can_write_mission(mission)):
        raise ForbiddenError("Stock or mission manager permission required for allocation custody")
    if not auth.can_manage_lot_balance(db, bal) and not auth.has_org_role(
        bal.organization_id, ORG_STOCK_WRITE_ROLES
    ):
        raise ForbiddenError("Stock owner authorization required for allocation custody mutation")


@router.post("/allocations/{allocation_id}/release", response_model=AllocationRead)
def release_allocation(
    allocation_id: uuid.UUID,
    payload: AllocationQuantityAction,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    _authorize_allocation_stock_mutation(db, auth, allocation_id)
    return idempotency_service.execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /allocations/{id}/release",
        idempotency_key=idempotency_key,
        request_payload={"allocation_id": str(allocation_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=AllocationRead,
        fn=lambda: inventory_service.release_allocation(
            db, allocation_id, payload, recorded_by_id=auth.user.id
        ),
    )


@router.post("/allocations/{allocation_id}/dispatch", response_model=AllocationRead)
def dispatch_allocation(
    allocation_id: uuid.UUID,
    payload: AllocationQuantityAction,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    _authorize_allocation_stock_mutation(db, auth, allocation_id)
    return idempotency_service.execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /allocations/{id}/dispatch",
        idempotency_key=idempotency_key,
        request_payload={"allocation_id": str(allocation_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=AllocationRead,
        fn=lambda: inventory_service.dispatch_allocation(
            db, allocation_id, payload, recorded_by_id=auth.user.id
        ),
    )


@router.post("/allocations/{allocation_id}/custody-disposition", response_model=AllocationRead)
def dispose_allocation_custody(
    allocation_id: uuid.UUID,
    payload: AllocationCustodyDisposition,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    _authorize_allocation_stock_mutation(db, auth, allocation_id)
    return idempotency_service.execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /allocations/{id}/custody-disposition",
        idempotency_key=idempotency_key,
        request_payload={"allocation_id": str(allocation_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=AllocationRead,
        fn=lambda: inventory_service.dispose_allocation_custody(
            db, allocation_id, payload, recorded_by_id=auth.user.id
        ),
    )


@router.get("/missions/{mission_id}/candidates", response_model=list[MissionCandidateRead])
def get_mission_candidates(
    mission_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> list[MissionCandidateRead]:
    mission = mission_crud.get_mission(db, mission_id)
    if not auth.can_read_mission(db, mission):
        raise NotFoundError("Mission")
    if not auth.can_write_mission(mission):
        raise ForbiddenError("Mission coordinator or operator role required to view candidates")
    return mission_service.mission_candidates(db, mission_id)


@router.post(
    "/missions/{mission_id}/assignments",
    response_model=AssignmentRead,
    status_code=status.HTTP_201_CREATED,
)
def offer_assignment(
    mission_id: uuid.UUID,
    payload: AssignmentCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    mission = mission_crud.get_mission(db, mission_id)
    if not auth.can_read_mission(db, mission):
        raise NotFoundError("Mission")
    if not auth.can_write_mission(mission):
        raise ForbiddenError("Not authorized to offer assignments for this mission")
    return idempotency_service.execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /missions/{id}/assignments",
        idempotency_key=idempotency_key,
        request_payload={"mission_id": str(mission_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_201_CREATED,
        response_model=AssignmentRead,
        fn=lambda: volunteer_service.offer_assignment(
            db, mission_id, payload, offered_by_id=auth.user.id
        ),
    )


@router.get("/missions/{mission_id}/assignments", response_model=Page[AssignmentRead])
def list_mission_assignments(
    mission_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    assignment_status: AssignmentStatus | None = None,
) -> Page[AssignmentRead]:
    mission = mission_crud.get_mission(db, mission_id)
    if not auth.can_read_mission(db, mission):
        raise NotFoundError("Mission")
    items, next_cursor = volunteer_crud.list_assignments(
        db,
        mission_id=mission_id,
        status=assignment_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, AssignmentRead)


@router.post(
    "/missions/{mission_id}/deliveries",
    response_model=DeliveryRead,
    status_code=status.HTTP_201_CREATED,
)
def create_delivery(
    mission_id: uuid.UUID,
    payload: DeliveryCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    mission = mission_crud.get_mission(db, mission_id)
    if not auth.can_read_mission(db, mission):
        raise NotFoundError("Mission")
    is_ops = auth.can_write_mission(mission)
    is_accepted_assignee = mission.id in auth.accepted_mission_ids
    if not (is_ops or is_accepted_assignee):
        raise ForbiddenError("Assigned responder or mission operator role required to report deliveries")
    if payload.assignment_id is not None and not is_ops:
        asgn = volunteer_crud.get_assignment(db, payload.assignment_id)
        if asgn.user_id != auth.user.id:
            raise ForbiddenError("Volunteers can only report deliveries under their own assignment")
    return idempotency_service.execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /missions/{id}/deliveries",
        idempotency_key=idempotency_key,
        request_payload={"mission_id": str(mission_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_201_CREATED,
        response_model=DeliveryRead,
        fn=lambda: delivery_service.create_delivery(
            db, mission_id, payload, reported_by_id=auth.user.id
        ),
    )
