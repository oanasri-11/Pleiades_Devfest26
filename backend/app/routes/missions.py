"""Mission lifecycle, allocation, candidate matching, assignment offering, and delivery submission routes."""

import uuid

from fastapi import APIRouter, status

from app.crud import inventory as inventory_crud
from app.crud import mission as mission_crud
from app.crud import volunteer as volunteer_crud
from app.models.enums import AllocationStatus, AssignmentStatus, MissionStatus, MissionType
from app.routes.deps import DBSession, Pagination, build_page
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
from app.services import inventory as inventory_service
from app.services import missions as mission_service
from app.services import volunteers as volunteer_service

router = APIRouter(tags=["missions"])


@router.post("/missions", response_model=MissionRead, status_code=status.HTTP_201_CREATED)
def create_mission(payload: MissionCreate, db: DBSession) -> MissionRead:
    return MissionRead.model_validate(mission_crud.create_mission(db, payload))


@router.get("/missions", response_model=Page[MissionRead])
def list_missions(
    db: DBSession,
    page: Pagination,
    incident_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    mission_type: MissionType | None = None,
    mission_status: MissionStatus | None = None,
) -> Page[MissionRead]:
    items, next_cursor = mission_crud.list_missions(
        db,
        incident_id=incident_id,
        organization_id=organization_id,
        region_id=region_id,
        mission_type=mission_type,
        status=mission_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, MissionRead)


@router.get("/missions/{mission_id}", response_model=MissionRead)
def get_mission(mission_id: uuid.UUID, db: DBSession) -> MissionRead:
    return MissionRead.model_validate(mission_crud.get_mission(db, mission_id))


@router.patch("/missions/{mission_id}", response_model=MissionRead)
def update_mission(mission_id: uuid.UUID, payload: MissionUpdate, db: DBSession) -> MissionRead:
    return MissionRead.model_validate(mission_crud.update_mission(db, mission_id, payload))


@router.post("/missions/{mission_id}/actions", response_model=MissionRead)
def mission_action(
    mission_id: uuid.UUID,
    payload: MissionActionRequest,
    db: DBSession,
) -> MissionRead:
    return MissionRead.model_validate(
        mission_service.perform_mission_action(db, mission_id, payload)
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
) -> AllocationRead:
    return AllocationRead.model_validate(
        inventory_service.reserve_allocation(db, mission_id, payload)
    )


@router.get("/missions/{mission_id}/allocations", response_model=Page[AllocationRead])
def list_mission_allocations(
    mission_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
    allocation_status: AllocationStatus | None = None,
) -> Page[AllocationRead]:
    mission_crud.get_mission(db, mission_id)
    items, next_cursor = inventory_crud.list_allocations(
        db,
        mission_id=mission_id,
        status=allocation_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, AllocationRead)


@router.get("/allocations/{allocation_id}", response_model=AllocationRead)
def get_allocation(allocation_id: uuid.UUID, db: DBSession) -> AllocationRead:
    return AllocationRead.model_validate(inventory_crud.get_allocation(db, allocation_id))


@router.post("/allocations/{allocation_id}/release", response_model=AllocationRead)
def release_allocation(
    allocation_id: uuid.UUID,
    payload: AllocationQuantityAction,
    db: DBSession,
) -> AllocationRead:
    return AllocationRead.model_validate(
        inventory_service.release_allocation(db, allocation_id, payload)
    )


@router.post("/allocations/{allocation_id}/dispatch", response_model=AllocationRead)
def dispatch_allocation(
    allocation_id: uuid.UUID,
    payload: AllocationQuantityAction,
    db: DBSession,
) -> AllocationRead:
    return AllocationRead.model_validate(
        inventory_service.dispatch_allocation(db, allocation_id, payload)
    )


@router.post("/allocations/{allocation_id}/custody-disposition", response_model=AllocationRead)
def dispose_allocation_custody(
    allocation_id: uuid.UUID,
    payload: AllocationCustodyDisposition,
    db: DBSession,
) -> AllocationRead:
    return AllocationRead.model_validate(
        inventory_service.dispose_allocation_custody(db, allocation_id, payload)
    )


@router.get("/missions/{mission_id}/candidates", response_model=list[MissionCandidateRead])
def get_mission_candidates(mission_id: uuid.UUID, db: DBSession) -> list[MissionCandidateRead]:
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
) -> AssignmentRead:
    return AssignmentRead.model_validate(
        volunteer_service.offer_assignment(db, mission_id, payload)
    )


@router.get("/missions/{mission_id}/assignments", response_model=Page[AssignmentRead])
def list_mission_assignments(
    mission_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
    assignment_status: AssignmentStatus | None = None,
) -> Page[AssignmentRead]:
    mission_crud.get_mission(db, mission_id)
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
) -> DeliveryRead:
    return DeliveryRead.model_validate(
        delivery_service.create_delivery(db, mission_id, payload)
    )
