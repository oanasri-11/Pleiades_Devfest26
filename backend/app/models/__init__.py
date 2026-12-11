"""Central export of all GAITH ORM models so Alembic metadata stays complete."""

from app.models.audit import AuditEvent
from app.models.beneficiary import Household, HouseholdMember, IdentityLink, Person
from app.models.delivery import Delivery, DeliveryItem
from app.models.device import CryptographicKey, Device, DeviceCertificate
from app.models.donation import CollectionPoint, DonationCampaign, DonationReceipt, Pledge
from app.models.geography import Assessment, Incident, Region
from app.models.identity import Role, User, UserRole
from app.models.inventory import (
    InventoryMovement,
    Item,
    Reservation,
    StockLocation,
    StockLot,
    Transfer,
    TransferItem,
)
from app.models.mission import Mission, MissionNeed
from app.models.need import Need, NeedEvent, Unit
from app.models.offline import (
    Conflict,
    EventRecipient,
    MessageEvent,
    RelayReceipt,
    SOSRequest,
    SyncBatch,
    SyncEvent,
    Tombstone,
)
from app.models.organization import Membership, Organization
from app.models.volunteer import (
    Credential,
    MissionAssignment,
    Skill,
    VolunteerProfile,
    VolunteerSkill,
)

__all__ = [
    "Assessment",
    "AuditEvent",
    "CollectionPoint",
    "Conflict",
    "Credential",
    "CryptographicKey",
    "Delivery",
    "DeliveryItem",
    "Device",
    "DeviceCertificate",
    "DonationCampaign",
    "DonationReceipt",
    "EventRecipient",
    "Household",
    "HouseholdMember",
    "IdentityLink",
    "Incident",
    "InventoryMovement",
    "Item",
    "Membership",
    "MessageEvent",
    "Mission",
    "MissionAssignment",
    "MissionNeed",
    "Need",
    "NeedEvent",
    "Organization",
    "Person",
    "Pledge",
    "Region",
    "RelayReceipt",
    "Reservation",
    "Role",
    "SOSRequest",
    "Skill",
    "StockLocation",
    "StockLot",
    "SyncBatch",
    "SyncEvent",
    "Tombstone",
    "Transfer",
    "TransferItem",
    "Unit",
    "User",
    "UserRole",
    "VolunteerProfile",
    "VolunteerSkill",
]
