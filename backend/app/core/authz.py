"""Centralized RBAC, ScopeGrant, and organization-level tenant isolation helpers."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
import uuid

from sqlalchemy import Select, and_, or_, select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError, ForbiddenError, NotFoundError
from app.database.base import ensure_aware, utc_now
from app.models.beneficiary import Beneficiary, IdentityLink
from app.models.delivery import Delivery, Feedback
from app.models.device import DeviceIdentity
from app.models.donation import CollectionPoint, PledgeGroup, Receipt
from app.models.enums import (
    AssignmentStatus,
    MembershipRole,
    MembershipStatus,
    ScopeResourceType,
)
from app.models.geography import Assessment, Incident, Region
from app.models.identity import Role, User, UserRole, UserSession
from app.models.inventory import Allocation, InventoryMovement, Lot, LotBalance, StockLocation
from app.models.mission import Mission, ServiceOutcome
from app.models.need import Need
from app.models.offline import Conflict, RescueEvidence, SOSRequest, SyncBatch
from app.models.organization import Membership, Organization, ScopeGrant
from app.models.report import Report
from app.models.transfer import Transfer
from app.models.volunteer import Assignment

PLATFORM_ADMIN_ROLES: frozenset[str] = frozenset({"admin", "administrator"})

ORG_ADMIN_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.OWNER, MembershipRole.ADMIN}
)
ORG_COORD_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.OWNER, MembershipRole.ADMIN, MembershipRole.COORDINATOR}
)
ORG_OPS_WRITE_ROLES: frozenset[MembershipRole] = frozenset(
    {
        MembershipRole.OWNER,
        MembershipRole.ADMIN,
        MembershipRole.COORDINATOR,
        MembershipRole.OPERATOR,
    }
)
ORG_STOCK_WRITE_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.OWNER, MembershipRole.ADMIN, MembershipRole.OPERATOR}
)
ORG_ASSESS_WRITE_ROLES: frozenset[MembershipRole] = frozenset(
    {
        MembershipRole.OWNER,
        MembershipRole.ADMIN,
        MembershipRole.COORDINATOR,
        MembershipRole.OPERATOR,
        MembershipRole.ASSESSOR,
    }
)
ORG_REPORT_CREATE_ROLES: frozenset[MembershipRole] = frozenset(
    {
        MembershipRole.OWNER,
        MembershipRole.ADMIN,
        MembershipRole.COORDINATOR,
        MembershipRole.OPERATOR,
        MembershipRole.ASSESSOR,
        MembershipRole.REPORTER,
    }
)
ORG_CASE_READ_ROLES: frozenset[MembershipRole] = frozenset(
    {
        MembershipRole.OWNER,
        MembershipRole.ADMIN,
        MembershipRole.COORDINATOR,
        MembershipRole.OPERATOR,
        MembershipRole.ASSESSOR,
        MembershipRole.MEMBER,
        MembershipRole.VIEWER,
    }
)
ORG_RESTRICTED_ROLES: frozenset[MembershipRole] = frozenset(
    {
        MembershipRole.OWNER,
        MembershipRole.ADMIN,
        MembershipRole.COORDINATOR,
        MembershipRole.OPERATOR,
        MembershipRole.ASSESSOR,
    }
)
ORG_VOLUNTEER_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.VOLUNTEER, MembershipRole.RESPONDER}
)

WRITE_GRANT_PERMISSIONS: frozenset[str] = frozenset(
    {"write", "coordinate", "admin", "manage", "verify"}
)
VERIFY_GRANT_PERMISSIONS: frozenset[str] = frozenset({"verify", "admin"})
STOCK_GRANT_PERMISSIONS: frozenset[str] = frozenset(
    {"manage_stock", "allocate", "write", "admin"}
)
RESTRICTED_GRANT_PERMISSIONS: frozenset[str] = frozenset({"read_restricted"})


def _build_region_descendants(db: Session) -> dict[uuid.UUID, frozenset[uuid.UUID]]:
    """Compute reflexive-transitive descendant sets for every Region row."""
    rows = db.execute(select(Region.id, Region.parent_id)).all()
    children: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    all_ids: list[uuid.UUID] = []
    for rid, pid in rows:
        all_ids.append(rid)
        if pid is not None:
            children[pid].append(rid)

    cache: dict[uuid.UUID, frozenset[uuid.UUID]] = {}
    for root in all_ids:
        seen: set[uuid.UUID] = {root}
        stack = [root]
        while stack:
            cur = stack.pop()
            for child in children.get(cur, ()):
                if child not in seen:
                    seen.add(child)
                    stack.append(child)
        cache[root] = frozenset(seen)
    return cache


@dataclass(frozen=True)
class AuthContext:
    """Loaded server-side authorization context for the current authenticated user."""

    user: User
    session: UserSession
    global_roles: frozenset[str]
    memberships: tuple[Membership, ...]
    scope_grants: tuple[ScopeGrant, ...]
    assigned_mission_ids: frozenset[uuid.UUID]
    accepted_mission_ids: frozenset[uuid.UUID]
    assigned_incident_ids: frozenset[uuid.UUID]
    region_descendants: dict[uuid.UUID, frozenset[uuid.UUID]]

    @classmethod
    def load(cls, db: Session, *, user: User, session: UserSession) -> "AuthContext":
        """Load active global roles, active org memberships, valid grants, and assignments."""
        now = utc_now()
        role_names = db.scalars(
            select(Role.name)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user.id)
        ).all()
        global_roles = frozenset(name.strip().lower() for name in role_names)

        memberships = tuple(
            db.scalars(
                select(Membership)
                .join(Organization, Membership.organization_id == Organization.id)
                .where(
                    Membership.user_id == user.id,
                    Membership.status == MembershipStatus.ACTIVE,
                    Organization.is_active.is_(True),
                )
            ).all()
        )

        raw_grants = db.scalars(
            select(ScopeGrant).where(
                ScopeGrant.subject_user_id == user.id,
                ScopeGrant.revoked_at.is_(None),
            )
        ).all()
        scope_grants = tuple(
            g
            for g in raw_grants
            if g.expires_at is None or ensure_aware(g.expires_at) > now
        )

        assignment_rows = db.execute(
            select(Assignment.mission_id, Assignment.status, Mission.incident_id)
            .join(Mission, Assignment.mission_id == Mission.id)
            .where(
                Assignment.user_id == user.id,
                Assignment.status.in_(
                    [
                        AssignmentStatus.OFFERED,
                        AssignmentStatus.ACCEPTED,
                        AssignmentStatus.COMPLETED,
                    ]
                ),
            )
        ).all()
        assigned_missions = frozenset(r[0] for r in assignment_rows)
        accepted_missions = frozenset(
            r[0] for r in assignment_rows if r[1] == AssignmentStatus.ACCEPTED
        )
        assigned_incidents = frozenset(r[2] for r in assignment_rows)

        region_descendants = _build_region_descendants(db)
        return cls(
            user=user,
            session=session,
            global_roles=global_roles,
            memberships=memberships,
            scope_grants=scope_grants,
            assigned_mission_ids=assigned_missions,
            accepted_mission_ids=accepted_missions,
            assigned_incident_ids=assigned_incidents,
            region_descendants=region_descendants,
        )

    @property
    def is_platform_admin(self) -> bool:
        return bool(self.global_roles & PLATFORM_ADMIN_ROLES)

    def covered_regions(self, root_region_id: uuid.UUID) -> frozenset[uuid.UUID]:
        return self.region_descendants.get(root_region_id, frozenset({root_region_id}))

    def org_ids(self, roles: frozenset[MembershipRole] | None = None) -> set[uuid.UUID]:
        return {
            m.organization_id
            for m in self.memberships
            if roles is None or m.org_role in roles
        }

    def grant_ids(
        self,
        resource_type: ScopeResourceType,
        permissions: frozenset[str] | None = None,
    ) -> set[uuid.UUID]:
        result: set[uuid.UUID] = set()
        for grant in self.scope_grants:
            if grant.resource_type != resource_type:
                continue
            if permissions is None or grant.permission.lower() in permissions:
                result.add(grant.resource_id)
        return result

    def granted_regions(self, permissions: frozenset[str] | None = None) -> set[uuid.UUID]:
        expanded: set[uuid.UUID] = set()
        for rid in self.grant_ids(ScopeResourceType.REGION, permissions):
            expanded.update(self.covered_regions(rid))
        return expanded

    def has_org_role(
        self,
        organization_id: uuid.UUID | None,
        roles: frozenset[MembershipRole],
        *,
        region_id: uuid.UUID | None = None,
    ) -> bool:
        if organization_id is None:
            return False
        for m in self.memberships:
            if m.organization_id != organization_id or m.org_role not in roles:
                continue
            if region_id is None or region_id in self.covered_regions(m.region_id):
                return True
        return False

    def has_org_any_role(
        self,
        organization_id: uuid.UUID | None,
        roles: frozenset[MembershipRole],
    ) -> bool:
        """Check membership role for an organization without requiring region match."""
        if organization_id is None:
            return False
        return any(
            m.organization_id == organization_id and m.org_role in roles
            for m in self.memberships
        )

    def has_grant(
        self,
        resource_type: ScopeResourceType,
        resource_id: uuid.UUID | None,
        permissions: frozenset[str] | None = None,
    ) -> bool:
        if resource_id is None:
            return False
        for grant in self.scope_grants:
            if grant.resource_type != resource_type:
                continue
            if permissions is not None and grant.permission.lower() not in permissions:
                continue
            if resource_type == ScopeResourceType.REGION:
                if resource_id in self.covered_regions(grant.resource_id):
                    return True
            elif grant.resource_id == resource_id:
                return True
        return False

    def resolve_target_organization_id(
        self,
        requested_org_id: uuid.UUID | None,
        *,
        roles: frozenset[MembershipRole],
        region_id: uuid.UUID | None = None,
    ) -> uuid.UUID:
        """Validate client-supplied organization_id or infer it from active memberships."""
        if requested_org_id is not None:
            if self.has_org_role(requested_org_id, roles, region_id=region_id):
                return requested_org_id
            # Also honor explicit ORGANIZATION write/coordinate grants when roles include ops write
            if roles <= ORG_OPS_WRITE_ROLES and self.has_grant(
                ScopeResourceType.ORGANIZATION, requested_org_id, WRITE_GRANT_PERMISSIONS
            ):
                return requested_org_id
            raise ForbiddenError(
                detail="Not authorized to act for the specified organization",
            )

        candidates = {
            m.organization_id
            for m in self.memberships
            if m.org_role in roles
            and (region_id is None or region_id in self.covered_regions(m.region_id))
        }
        if not candidates:
            raise ForbiddenError(
                detail="You do not hold a required organization role for this operation",
            )
        if len(candidates) > 1:
            raise BusinessRuleError(
                code="ORGANIZATION_REQUIRED",
                detail="organization_id is required when acting across multiple organizations",
            )
        return next(iter(candidates))

    def require_platform_admin(self, detail: str = "Administrator role required") -> None:
        if not self.is_platform_admin:
            raise ForbiddenError(detail=detail)

    def require_org_admin_or_platform(
        self,
        organization_id: uuid.UUID,
        *,
        owner_only: bool = False,
    ) -> None:
        if self.is_platform_admin:
            return
        allowed_roles = (
            frozenset({MembershipRole.OWNER}) if owner_only else ORG_ADMIN_ROLES
        )
        if not self.has_org_any_role(organization_id, allowed_roles):
            raise ForbiddenError(detail="Organization administrator permission required")

    def validate_org_query_filter(
        self,
        organization_id: uuid.UUID | None,
        *,
        allow_admin: bool = False,
        roles: frozenset[MembershipRole] | None = None,
    ) -> None:
        """Reject explicit ?organization_id=<other_org> filters that the caller cannot access."""
        if organization_id is None:
            return
        if allow_admin and self.is_platform_admin:
            return
        allowed = self.org_ids(roles) | self.grant_ids(ScopeResourceType.ORGANIZATION)
        if organization_id not in allowed:
            raise ForbiddenError(
                detail="Not authorized to filter records for the specified organization",
            )

    def accessible_case_org_ids(self, roles: frozenset[MembershipRole] | None = None) -> set[uuid.UUID]:
        return self.org_ids(roles) | self.grant_ids(ScopeResourceType.ORGANIZATION)

    def _org_region_match(
        self,
        org_id: uuid.UUID | None,
        region_id: uuid.UUID | None,
        roles: frozenset[MembershipRole],
    ) -> bool:
        return self.has_org_role(org_id, roles, region_id=region_id)

    def can_read_incident(self, inc: Incident) -> bool:
        if self._org_region_match(inc.owner_organization_id, inc.region_id, ORG_CASE_READ_ROLES):
            return True
        if self.has_grant(ScopeResourceType.INCIDENT, inc.id):
            return True
        if self.has_grant(ScopeResourceType.REGION, inc.region_id):
            return True
        if self.has_grant(ScopeResourceType.ORGANIZATION, inc.owner_organization_id):
            return True
        if inc.id in self.assigned_incident_ids:
            return True
        return False

    def can_write_incident(self, inc: Incident) -> bool:
        if self._org_region_match(inc.owner_organization_id, inc.region_id, ORG_OPS_WRITE_ROLES):
            return True
        if self.has_grant(ScopeResourceType.INCIDENT, inc.id, WRITE_GRANT_PERMISSIONS):
            return True
        if self.has_grant(
            ScopeResourceType.ORGANIZATION, inc.owner_organization_id, WRITE_GRANT_PERMISSIONS
        ):
            return True
        return False

    def can_read_beneficiary(self, ben: Beneficiary) -> bool:
        if self._org_region_match(ben.organization_id, ben.region_id, ORG_CASE_READ_ROLES):
            return True
        if self.has_grant(ScopeResourceType.ORGANIZATION, ben.organization_id):
            return True
        if self.has_grant(ScopeResourceType.REGION, ben.region_id):
            return True
        return False

    def can_write_beneficiary(self, ben: Beneficiary) -> bool:
        if self._org_region_match(ben.organization_id, ben.region_id, ORG_ASSESS_WRITE_ROLES):
            return True
        if self.has_grant(
            ScopeResourceType.ORGANIZATION, ben.organization_id, WRITE_GRANT_PERMISSIONS
        ):
            return True
        return False

    def can_read_restricted_beneficiary(self, ben: Beneficiary) -> bool:
        if self.has_org_role(ben.organization_id, ORG_RESTRICTED_ROLES, region_id=ben.region_id):
            return True
        if self.has_grant(
            ScopeResourceType.ORGANIZATION, ben.organization_id, RESTRICTED_GRANT_PERMISSIONS
        ):
            return True
        if self.has_grant(ScopeResourceType.REGION, ben.region_id, RESTRICTED_GRANT_PERMISSIONS):
            return True
        return False

    def can_read_report(self, db: Session, rep: Report) -> bool:
        if rep.submitted_by_user_id == self.user.id:
            return True
        if self._org_region_match(
            rep.submitted_by_organization_id, rep.region_id, ORG_CASE_READ_ROLES
        ):
            return True
        inc = db.get(Incident, rep.incident_id)
        if inc is not None and self.can_read_incident(inc):
            return True
        if self.has_grant(ScopeResourceType.REPORT, rep.id):
            return True
        if self.has_grant(ScopeResourceType.REGION, rep.region_id):
            return True
        if self.has_grant(ScopeResourceType.ORGANIZATION, rep.submitted_by_organization_id):
            return True
        return False

    def can_verify_report(self, db: Session, rep: Report) -> bool:
        if self._org_region_match(
            rep.submitted_by_organization_id, rep.region_id, ORG_OPS_WRITE_ROLES
        ):
            return True
        inc = db.get(Incident, rep.incident_id)
        if inc is not None and self._org_region_match(
            inc.owner_organization_id, inc.region_id, ORG_OPS_WRITE_ROLES
        ):
            return True
        if self.has_grant(ScopeResourceType.REPORT, rep.id, VERIFY_GRANT_PERMISSIONS | WRITE_GRANT_PERMISSIONS):
            return True
        if self.has_grant(
            ScopeResourceType.INCIDENT,
            rep.incident_id,
            VERIFY_GRANT_PERMISSIONS | WRITE_GRANT_PERMISSIONS,
        ):
            return True
        return False

    def can_read_restricted_report(self, db: Session, rep: Report) -> bool:
        if self._org_region_match(
            rep.submitted_by_organization_id, rep.region_id, ORG_RESTRICTED_ROLES
        ):
            return True
        inc = db.get(Incident, rep.incident_id)
        if inc is not None and self._org_region_match(
            inc.owner_organization_id, inc.region_id, ORG_RESTRICTED_ROLES
        ):
            return True
        if self.has_grant(ScopeResourceType.REPORT, rep.id, RESTRICTED_GRANT_PERMISSIONS):
            return True
        if self.has_grant(ScopeResourceType.INCIDENT, rep.incident_id, RESTRICTED_GRANT_PERMISSIONS):
            return True
        if self.has_grant(ScopeResourceType.REGION, rep.region_id, RESTRICTED_GRANT_PERMISSIONS):
            return True
        if self.has_grant(
            ScopeResourceType.ORGANIZATION,
            rep.submitted_by_organization_id,
            RESTRICTED_GRANT_PERMISSIONS,
        ):
            return True
        # Accepted field responders assigned to a mission on this incident need site details
        if rep.incident_id in self.assigned_incident_ids and self.accepted_mission_ids:
            has_accepted_on_incident = (
                db.scalars(
                    select(Mission.id).where(
                        Mission.incident_id == rep.incident_id,
                        Mission.id.in_(self.accepted_mission_ids),
                    )
                ).first()
                is not None
            )
            if has_accepted_on_incident:
                return True
        return False

    def can_read_assessment(self, db: Session, ass: Assessment) -> bool:
        if ass.observer_user_id == self.user.id:
            return True
        if self._org_region_match(
            ass.observer_organization_id, ass.region_id, ORG_CASE_READ_ROLES
        ):
            return True
        if ass.incident_id is not None:
            inc = db.get(Incident, ass.incident_id)
            if inc is not None and self.can_read_incident(inc):
                return True
        if self.has_grant(ScopeResourceType.REGION, ass.region_id):
            return True
        if self.has_grant(ScopeResourceType.ORGANIZATION, ass.observer_organization_id):
            return True
        return False

    def can_write_assessment(self, db: Session, ass: Assessment, *, verifying: bool = False) -> bool:
        roles = ORG_OPS_WRITE_ROLES if verifying else ORG_ASSESS_WRITE_ROLES
        grant_perms = (
            (VERIFY_GRANT_PERMISSIONS | WRITE_GRANT_PERMISSIONS)
            if verifying
            else WRITE_GRANT_PERMISSIONS
        )
        if self._org_region_match(ass.observer_organization_id, ass.region_id, roles):
            return True
        if ass.incident_id is not None:
            inc = db.get(Incident, ass.incident_id)
            if inc is not None and self._org_region_match(
                inc.owner_organization_id, inc.region_id, roles
            ):
                return True
            if self.has_grant(ScopeResourceType.INCIDENT, ass.incident_id, grant_perms):
                return True
        if self.has_grant(ScopeResourceType.ORGANIZATION, ass.observer_organization_id, grant_perms):
            return True
        return False

    def can_read_restricted_assessment(self, db: Session, ass: Assessment) -> bool:
        if self._org_region_match(
            ass.observer_organization_id, ass.region_id, ORG_RESTRICTED_ROLES
        ):
            return True
        if ass.incident_id is not None:
            inc = db.get(Incident, ass.incident_id)
            if inc is not None and self._org_region_match(
                inc.owner_organization_id, inc.region_id, ORG_RESTRICTED_ROLES
            ):
                return True
            if self.has_grant(
                ScopeResourceType.INCIDENT, ass.incident_id, RESTRICTED_GRANT_PERMISSIONS
            ):
                return True
        if self.has_grant(ScopeResourceType.REGION, ass.region_id, RESTRICTED_GRANT_PERMISSIONS):
            return True
        if self.has_grant(
            ScopeResourceType.ORGANIZATION,
            ass.observer_organization_id,
            RESTRICTED_GRANT_PERMISSIONS,
        ):
            return True
        if ass.incident_id in self.assigned_incident_ids and self.accepted_mission_ids:
            has_accepted_on_incident = (
                db.scalars(
                    select(Mission.id).where(
                        Mission.incident_id == ass.incident_id,
                        Mission.id.in_(self.accepted_mission_ids),
                    )
                ).first()
                is not None
            )
            if has_accepted_on_incident:
                return True
        return False

    def can_read_need(self, db: Session, need: Need) -> bool:
        if self._org_region_match(need.owner_organization_id, need.region_id, ORG_CASE_READ_ROLES):
            return True
        inc = db.get(Incident, need.incident_id)
        if inc is not None and self.can_read_incident(inc):
            return True
        return False

    def can_write_need(self, db: Session, need: Need) -> bool:
        if self._org_region_match(need.owner_organization_id, need.region_id, ORG_OPS_WRITE_ROLES):
            return True
        inc = db.get(Incident, need.incident_id)
        if inc is not None and self.can_write_incident(inc):
            return True
        if self.has_grant(
            ScopeResourceType.ORGANIZATION, need.owner_organization_id, WRITE_GRANT_PERMISSIONS
        ):
            return True
        return False

    def can_read_mission(self, db: Session, mission: Mission) -> bool:
        if self._org_region_match(mission.organization_id, mission.region_id, ORG_CASE_READ_ROLES):
            return True
        if mission.id in self.assigned_mission_ids:
            return True
        if self.has_grant(ScopeResourceType.MISSION, mission.id):
            return True
        if self.has_grant(ScopeResourceType.INCIDENT, mission.incident_id):
            return True
        if self.has_grant(ScopeResourceType.ORGANIZATION, mission.organization_id):
            return True
        if self.has_grant(ScopeResourceType.REGION, mission.region_id):
            return True
        return False

    def can_write_mission(self, mission: Mission) -> bool:
        if self._org_region_match(mission.organization_id, mission.region_id, ORG_OPS_WRITE_ROLES):
            return True
        if self.has_grant(ScopeResourceType.MISSION, mission.id, WRITE_GRANT_PERMISSIONS):
            return True
        if self.has_grant(ScopeResourceType.INCIDENT, mission.incident_id, WRITE_GRANT_PERMISSIONS):
            return True
        if self.has_grant(
            ScopeResourceType.ORGANIZATION, mission.organization_id, WRITE_GRANT_PERMISSIONS
        ):
            return True
        return False

    def can_manage_stock_location(self, loc: StockLocation) -> bool:
        if self._org_region_match(loc.organization_id, loc.region_id, ORG_STOCK_WRITE_ROLES):
            return True
        if self.has_grant(ScopeResourceType.STOCK_LOCATION, loc.id, STOCK_GRANT_PERMISSIONS):
            return True
        return False

    def can_read_stock_location(self, loc: StockLocation) -> bool:
        if self._org_region_match(loc.organization_id, loc.region_id, ORG_CASE_READ_ROLES):
            return True
        if self.has_grant(ScopeResourceType.STOCK_LOCATION, loc.id):
            return True
        if self.has_grant(ScopeResourceType.ORGANIZATION, loc.organization_id):
            return True
        return False

    def can_manage_lot_balance(self, db: Session, bal: LotBalance) -> bool:
        loc = db.get(StockLocation, bal.location_id)
        if loc is None:
            return False
        return self.can_manage_stock_location(loc)

    def can_read_lot_balance(self, db: Session, bal: LotBalance) -> bool:
        loc = db.get(StockLocation, bal.location_id)
        if loc is None:
            return False
        return self.can_read_stock_location(loc)

    def require_any_operational_role(
        self,
        roles: frozenset[MembershipRole],
        *,
        grant_types: Iterable[ScopeResourceType] = (),
        grant_permissions: frozenset[str] | None = None,
        allow_platform_admin: bool = False,
        detail: str = "You do not have permission to perform this action",
    ) -> None:
        """Deny-by-default pre-check before touching or validating tenant resources."""
        if allow_platform_admin and self.is_platform_admin:
            return
        if any(m.org_role in roles for m in self.memberships):
            return
        for gt in grant_types:
            if self.grant_ids(gt, grant_permissions):
                return
        raise ForbiddenError(detail=detail)
