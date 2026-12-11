"""Domain enumerations aligned with the GAITH architecture specification."""

from enum import IntEnum, StrEnum
from typing import TypeVar

from sqlalchemy import Enum as SAEnum

E = TypeVar("E", bound=StrEnum)


def sa_enum(enum_cls: type[E], *, name: str | None = None, length: int = 64) -> SAEnum:
    """Create a portable, constrained string Enum column type for SQLite and PostgreSQL."""
    return SAEnum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=length,
        values_callable=lambda cls: [member.value for member in cls],
    )


class OrganizationType(StrEnum):
    NGO = "ngo"
    GOVERNMENT = "government"
    COMMUNITY_GROUP = "community_group"
    MEDICAL = "medical"
    LOGISTICS = "logistics"
    INTERNATIONAL_AGENCY = "international_agency"
    OTHER = "other"


class OrganizationVerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    SUSPENDED = "suspended"
    REJECTED = "rejected"


class MembershipRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    COORDINATOR = "coordinator"
    OPERATOR = "operator"
    ASSESSOR = "assessor"
    REPORTER = "reporter"
    VOLUNTEER = "volunteer"
    RESPONDER = "responder"
    MEMBER = "member"
    VIEWER = "viewer"


class MembershipStatus(StrEnum):
    INVITED = "invited"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


class ScopeResourceType(StrEnum):
    INCIDENT = "incident"
    REGION = "region"
    ORGANIZATION = "organization"
    STOCK_LOCATION = "stock_location"
    MISSION = "mission"
    REPORT = "report"


class IncidentSeverity(StrEnum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class IncidentStatus(StrEnum):
    ACTIVE = "active"
    MONITORING = "monitoring"
    CONTAINED = "contained"
    RESOLVED = "resolved"
    ARCHIVED = "archived"


class ObserverType(StrEnum):
    USER = "user"
    ORGANIZATION = "organization"
    DEVICE = "device"
    EXTERNAL_SOURCE = "external_source"


class VerificationStatus(StrEnum):
    REPORTED = "reported"
    VERIFIED = "verified"
    REJECTED = "rejected"


class SourceConfidence(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class BeneficiaryType(StrEnum):
    INDIVIDUAL = "individual"
    HOUSEHOLD = "household"


class HouseholdRelationshipRole(StrEnum):
    HEAD = "head"
    SPOUSE = "spouse"
    CHILD = "child"
    PARENT = "parent"
    SIBLING = "sibling"
    EXTENDED_FAMILY = "extended_family"
    DEPENDENT = "dependent"
    OTHER = "other"


class ReportSourceType(StrEnum):
    OFFLINE_SOS = "offline_sos"
    FIELD_STAFF = "field_staff"
    COMMUNITY_REPORTER = "community_reporter"
    PARTNER_ORG = "partner_org"


class NeedSubjectType(StrEnum):
    INCIDENT = "incident"
    BENEFICIARY = "beneficiary"
    AREA = "area"


class NeedCategory(StrEnum):
    RESCUE = "rescue"
    MEDICAL = "medical"
    WATER = "water"
    BLANKETS_SUPPLIES = "blankets_supplies"
    FOOD = "food"
    SHELTER = "shelter"
    HYGIENE = "hygiene"
    OTHER = "other"


class NeedPriority(StrEnum):
    ROUTINE = "routine"
    URGENT = "urgent"
    CRITICAL = "critical"


class NeedVerificationStatus(StrEnum):
    REPORTED = "reported"
    VERIFIED = "verified"
    REJECTED = "rejected"


class NeedFulfillmentStatus(StrEnum):
    OPEN = "open"
    PARTIAL = "partial"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"


class CollectionPointStatus(StrEnum):
    ACTIVE = "active"
    TEMPORARILY_CLOSED = "temporarily_closed"
    CLOSED = "closed"


class PledgeStatus(StrEnum):
    ACTIVE = "active"
    PARTIALLY_RECEIVED = "partially_received"
    RECEIVED = "received"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class ItemCategory(StrEnum):
    FOOD = "food"
    WATER = "water"
    MEDICAL = "medical"
    SHELTER = "shelter"
    BLANKETS_SUPPLIES = "blankets_supplies"
    HYGIENE = "hygiene"
    EQUIPMENT = "equipment"
    OTHER = "other"


class ItemCondition(StrEnum):
    NEW = "new"
    GOOD = "good"
    FAIR = "fair"
    DAMAGED = "damaged"
    QUARANTINED = "quarantined"
    EXPIRED = "expired"


class StockLocationType(StrEnum):
    WAREHOUSE = "warehouse"
    HUB = "hub"
    COLLECTION_POINT = "collection_point"
    CLINIC = "clinic"
    SHELTER_STORE = "shelter_store"


class LotEligibilityStatus(StrEnum):
    ELIGIBLE = "eligible"
    QUARANTINED = "quarantined"
    EXPIRED = "expired"
    DEPLETED = "depleted"


class InventoryMovementType(StrEnum):
    RECEIPT = "receipt"
    RESERVE = "reserve"
    RELEASE = "release"
    ISSUE = "issue"
    CONFIRM_DELIVERY = "confirm_delivery"
    TRANSFER_OUT = "transfer_out"
    TRANSFER_IN = "transfer_in"
    RETURN = "return"
    LOSS = "loss"
    ADJUSTMENT = "adjustment"


class AllocationStatus(StrEnum):
    RESERVED = "reserved"
    DISPATCHED = "dispatched"
    PARTIALLY_CONFIRMED = "partially_confirmed"
    CONFIRMED = "confirmed"
    RELEASED = "released"
    CANCELLED = "cancelled"


class MissionType(StrEnum):
    COMMODITY = "commodity"
    RESCUE = "rescue"
    MEDICAL = "medical"
    ASSESSMENT = "assessment"
    SERVICE = "service"


class MissionStatus(StrEnum):
    OPEN = "open"
    RESERVED = "reserved"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class VolunteerAvailabilityStatus(StrEnum):
    AVAILABLE = "available"
    DEPLOYED = "deployed"
    UNAVAILABLE = "unavailable"


class CredentialVerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    EXPIRED = "expired"
    REVOKED = "revoked"
    REJECTED = "rejected"


class AssignmentStatus(StrEnum):
    OFFERED = "offered"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    REVOKED = "revoked"
    COMPLETED = "completed"


class DeliveryReviewStatus(StrEnum):
    REPORTED = "reported"
    VERIFIED = "verified"
    REJECTED = "rejected"


class DeviceRole(StrEnum):
    ORIGIN = "origin"
    RELAY = "relay"
    GATEWAY = "gateway"
    RESCUE = "rescue"
    GATEWAY_AND_RESCUE = "gateway_and_rescue"


class KeyPurpose(StrEnum):
    SIGNING = "signing"
    ENCRYPTION = "encryption"


class SOSLifecycleStatus(StrEnum):
    OPEN = "open"
    CLAIMED = "claimed"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED_CANCELLED = "closed_cancelled"


class MessageKind(StrEnum):
    SOS = "SOS"
    UPDATE = "UPDATE"
    CANCEL = "CANCEL"
    ACK = "ACK"
    ALERT = "ALERT"


class MessageDisposition(StrEnum):
    ACCEPTED = "accepted"
    DUPLICATE = "duplicate"
    PENDING_DEPENDENCY = "pending_dependency"
    CONFLICT = "conflict"
    REJECTED = "rejected"
    RETRY_LATER = "retry_later"


class WireStatusCode(IntEnum):
    GATEWAY_QUEUED = 1
    PLATFORM_RECEIVED = 2
    RESCUE_RECEIVED = 3
    LOCAL_CLAIMED = 4
    LOCAL_IN_PROGRESS = 5
    LOCAL_OUTCOME_REPORTED = 6
    CLAIMED = 7
    IN_PROGRESS = 8
    RESOLVED = 9
    CLOSED_CANCELLED = 10


class OutboxSigningStatus(StrEnum):
    PENDING = "pending"
    SIGNED = "signed"
    EXPIRED = "expired"


class ConflictType(StrEnum):
    REVISION_COLLISION = "revision_collision"
    ISSUER_SEQUENCE_COLLISION = "issuer_sequence_collision"
    POST_CLOSURE_REVISION = "post_closure_revision"
    COMPETING_LOCAL_CLAIM = "competing_local_claim"
    REVOKED_OR_EXPIRED_KEY = "revoked_or_expired_key"
    UNAUTHORIZED_ACTION = "unauthorized_action"


class ConflictResolutionStatus(StrEnum):
    OPEN = "open"
    UNDER_REVIEW = "under_review"
    RETAINED = "retained"
    LINKED = "linked"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    RESOLVED = "resolved"


class IdentityLinkType(StrEnum):
    CANDIDATE = "candidate"
    LINK = "link"
    MERGE = "merge"
    REVERSAL = "reversal"


class TransferStatus(StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    RESERVED = "reserved"
    DISPATCHED = "dispatched"
    RECEIVED = "received"
    DISCREPANCY = "discrepancy"
    CANCELLED = "cancelled"


class CustodyDisposition(StrEnum):
    RETURNED = "returned"
    LOST = "lost"
