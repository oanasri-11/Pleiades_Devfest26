"""Central export of all GAITH ORM models for Alembic metadata registration."""

from app.models.audit import AuditEvent, IdempotencyRecord
from app.models.beneficiary import Beneficiary, IdentityLink
from app.models.delivery import Delivery, DeliveryLine, Feedback
from app.models.device import DeviceCredential, DeviceIdentity
from app.models.donation import CollectionPoint, Pledge, PledgeGroup, Receipt
from app.models.geography import Assessment, Incident, Region
from app.models.identity import EnrollmentInvitation, Role, User, UserRole, UserSession
from app.models.inventory import (
    Allocation,
    InventoryMovement,
    Item,
    Lot,
    LotBalance,
    StockLocation,
)
from app.models.mission import Mission, ServiceOutcome
from app.models.need import Need, NeedRevision
from app.models.offline import (
    Conflict,
    EventRecipient,
    MessageEvent,
    RescueEvidence,
    SOSRequest,
    StatusGrant,
    StatusIntent,
    SyncBatch,
    SyncBatchItem,
)
from app.models.organization import Membership, Organization, ScopeGrant
from app.models.report import Report, ReportIncidentLink
from app.models.transfer import Transfer, TransferLine
from app.models.volunteer import Assignment, Availability, Qualification, Skill

from app.models.discovery import DiscoveryMission, DiscoveryObservation, DiscoveryZone  # noqa: E402,F401
from app.models.mesh import MeshAck, MeshPacket  # noqa: E402,F401

__all__ = [
    "DiscoveryMission",
    "DiscoveryObservation",
    "DiscoveryZone",
    "MeshAck",
    "MeshPacket",
    "Allocation",
    "Assessment",
    "Assignment",
    "AuditEvent",
    "Availability",
    "Beneficiary",
    "CollectionPoint",
    "Conflict",
    "Delivery",
    "DeliveryLine",
    "DeviceCredential",
    "DeviceIdentity",
    "EnrollmentInvitation",
    "EventRecipient",
    "Feedback",
    "IdempotencyRecord",
    "IdentityLink",
    "Incident",
    "InventoryMovement",
    "Item",
    "Lot",
    "LotBalance",
    "Membership",
    "MessageEvent",
    "Mission",
    "Need",
    "NeedRevision",
    "Organization",
    "Pledge",
    "PledgeGroup",
    "Qualification",
    "Receipt",
    "Region",
    "Report",
    "ReportIncidentLink",
    "RescueEvidence",
    "Role",
    "SOSRequest",
    "ScopeGrant",
    "ServiceOutcome",
    "Skill",
    "StatusGrant",
    "StatusIntent",
    "StockLocation",
    "SyncBatch",
    "SyncBatchItem",
    "Transfer",
    "TransferLine",
    "User",
    "UserRole",
    "UserSession",
]
