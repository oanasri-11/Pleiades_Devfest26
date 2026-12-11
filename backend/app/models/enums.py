"""Domain enumerations shared across ORM models and Pydantic schemas."""

from enum import StrEnum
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
    MEMBER = "member"
    VIEWER = "viewer"


class MembershipStatus(StrEnum):
    INVITED = "invited"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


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
    UNVERIFIED = "unverified"
    PENDING_REVIEW = "pending_review"
    VERIFIED = "verified"
    REJECTED = "rejected"


class HouseholdStatus(StrEnum):
    ACTIVE = "active"
    DISPLACED = "displaced"
    RELOCATED = "relocated"
    INACTIVE = "inactive"
    MERGED = "merged"


class HouseholdRelationshipRole(StrEnum):
    HEAD = "head"
    SPOUSE = "spouse"
    CHILD = "child"
    PARENT = "parent"
    SIBLING = "sibling"
    EXTENDED_FAMILY = "extended_family"
    DEPENDENT = "dependent"
    OTHER = "other"


class IdentityLinkType(StrEnum):
    DUPLICATE_CANDIDATE = "duplicate_candidate"
    CONFIRMED_DUPLICATE = "confirmed_duplicate"
    NOT_DUPLICATE = "not_duplicate"
    FAMILY_RELATION = "family_relation"


class IdentityReviewStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    APPROVED_MERGE = "approved_merge"
    REJECTED = "rejected"
    DEFERRED = "deferred"


class UnitCategory(StrEnum):
    MASS = "mass"
    VOLUME = "volume"
    COUNT = "count"
    PACK = "pack"
    MEDICAL = "medical"
    SHELTER = "shelter"
    OTHER = "other"


class NeedCategory(StrEnum):
    FOOD = "food"
    WATER = "water"
    MEDICAL = "medical"
    SHELTER = "shelter"
    CLOTHING = "clothing"
    HYGIENE = "hygiene"
    ENERGY = "energy"
    RESCUE = "rescue"
    COMMUNICATION = "communication"
    LOGISTICS = "logistics"
    OTHER = "other"


class NeedPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class NeedVerificationStatus(StrEnum):
    REPORTED = "reported"
    UNDER_REVIEW = "under_review"
    VERIFIED = "verified"
    REJECTED = "rejected"


class NeedFulfillmentStatus(StrEnum):
    OPEN = "open"
    PARTIALLY_FULFILLED = "partially_fulfilled"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"
    CLOSED = "closed"


class NeedEventType(StrEnum):
    CREATED = "created"
    VERIFICATION_CHANGED = "verification_changed"
    FULFILLMENT_CHANGED = "fulfillment_changed"
    PRIORITY_CHANGED = "priority_changed"
    QUANTITY_UPDATED = "quantity_updated"
    NOTE_ADDED = "note_added"


class CollectionPointStatus(StrEnum):
    ACTIVE = "active"
    TEMPORARILY_CLOSED = "temporarily_closed"
    CLOSED = "closed"


class CampaignStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class PledgeStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PARTIALLY_RECEIVED = "partially_received"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class ItemCondition(StrEnum):
    NEW = "new"
    GOOD = "good"
    FAIR = "fair"
    DAMAGED = "damaged"
    QUARANTINED = "quarantined"
    EXPIRED = "expired"


class ItemCategory(StrEnum):
    FOOD = "food"
    WATER = "water"
    MEDICAL = "medical"
    SHELTER = "shelter"
    CLOTHING = "clothing"
    HYGIENE = "hygiene"
    ENERGY = "energy"
    EQUIPMENT = "equipment"
    COMMUNICATION = "communication"
    OTHER = "other"


class StockLocationType(StrEnum):
    WAREHOUSE = "warehouse"
    HUB = "hub"
    MOBILE_UNIT = "mobile_unit"
    COLLECTION_POINT = "collection_point"
    CLINIC = "clinic"
    SHELTER_STORE = "shelter_store"


class StockLotStatus(StrEnum):
    AVAILABLE = "available"
    DEPLETED = "depleted"
    QUARANTINED = "quarantined"
    EXPIRED = "expired"
    CLOSED = "closed"


class InventoryMovementType(StrEnum):
    RECEIPT = "receipt"
    ISSUE = "issue"
    TRANSFER_OUT = "transfer_out"
    TRANSFER_IN = "transfer_in"
    LOSS = "loss"
    CORRECTION = "correction"
    RETURN = "return"


class ReservationStatus(StrEnum):
    ACTIVE = "active"
    PARTIALLY_RELEASED = "partially_released"
    FULFILLED = "fulfilled"
    RELEASED = "released"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class TransferStatus(StrEnum):
    REQUESTED = "requested"
    APPROVED = "approved"
    IN_TRANSIT = "in_transit"
    PARTIALLY_RECEIVED = "partially_received"
    RECEIVED = "received"
    CANCELLED = "cancelled"


class MissionType(StrEnum):
    DISTRIBUTION = "distribution"
    RESCUE = "rescue"
    MEDICAL = "medical"
    ASSESSMENT = "assessment"
    EVACUATION = "evacuation"
    LOGISTICS = "logistics"
    OTHER = "other"


class MissionStatus(StrEnum):
    PLANNED = "planned"
    ACTIVE = "active"
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    COMPLETED = "completed"
    ABORTED = "aborted"


class VolunteerAvailabilityStatus(StrEnum):
    AVAILABLE = "available"
    DEPLOYED = "deployed"
    UNAVAILABLE = "unavailable"
    ON_LEAVE = "on_leave"


class SkillProficiencyLevel(StrEnum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    CERTIFIED = "certified"


class SkillVerificationStatus(StrEnum):
    SELF_REPORTED = "self_reported"
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


class CredentialVerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    EXPIRED = "expired"
    REVOKED = "revoked"
    REJECTED = "rejected"


class MissionAssignmentStatus(StrEnum):
    INVITED = "invited"
    ASSIGNED = "assigned"
    ACCEPTED = "accepted"
    ACTIVE = "active"
    COMPLETED = "completed"
    DECLINED = "declined"
    CANCELLED = "cancelled"


class DeliveryStatus(StrEnum):
    SCHEDULED = "scheduled"
    DISPATCHED = "dispatched"
    DELIVERED = "delivered"
    PARTIALLY_DELIVERED = "partially_delivered"
    FAILED = "failed"
    CANCELLED = "cancelled"


class DeliveryVerificationStatus(StrEnum):
    UNVERIFIED = "unverified"
    CONFIRMED_BY_TEAM = "confirmed_by_team"
    CONFIRMED_BY_RECIPIENT = "confirmed_by_recipient"
    DISPUTED = "disputed"


class DeviceType(StrEnum):
    MOBILE_ANDROID = "mobile_android"
    MOBILE_IOS = "mobile_ios"
    GATEWAY = "gateway"
    RELAY_NODE = "relay_node"
    FIELD_TERMINAL = "field_terminal"
    OTHER = "other"


class DeviceStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"
    RETIRED = "retired"


class KeyPurpose(StrEnum):
    SIGNING = "signing"
    ENCRYPTION = "encryption"


class SOSLifecycleStatus(StrEnum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    DISPATCHED = "dispatched"
    RESOLVED = "resolved"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class MessageEventType(StrEnum):
    SOS_CREATE = "sos_create"
    SOS_UPDATE = "sos_update"
    SOS_ACK = "sos_ack"
    SOS_TOMBSTONE = "sos_tombstone"
    RELAY_CONTROL = "relay_control"


class RelayReceiptState(StrEnum):
    STORED = "STORED"
    RELAYED = "RELAYED"
    GATEWAY_QUEUED = "GATEWAY_QUEUED"
    PLATFORM_RECEIVED = "PLATFORM_RECEIVED"
    RESCUE_RECEIVED = "RESCUE_RECEIVED"


class TombstoneReasonCode(StrEnum):
    RESCUED = "rescued"
    DUPLICATE = "duplicate"
    FALSE_ALARM = "false_alarm"
    CANCELLED_BY_ORIGIN = "cancelled_by_origin"
    EXPIRED = "expired"
    ADMINISTRATIVE_CLOSE = "administrative_close"


class SyncBatchStatus(StrEnum):
    RECEIVED = "received"
    PROCESSING = "processing"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"


class SyncEventProcessingStatus(StrEnum):
    ACCEPTED = "accepted"
    DUPLICATE_IGNORED = "duplicate_ignored"
    REJECTED = "rejected"
    CONFLICT_FLAGGED = "conflict_flagged"


class ConflictType(StrEnum):
    REVISION_DIVERGENCE = "revision_divergence"
    POST_TOMBSTONE_UPDATE = "post_tombstone_update"
    UNAUTHORIZED_TERMINAL_ATTEMPT = "unauthorized_terminal_attempt"
    DUPLICATE_REQUEST_KEY = "duplicate_request_key"
    SIGNATURE_OR_CERT_MISMATCH = "signature_or_cert_mismatch"


class ConflictResolutionStatus(StrEnum):
    OPEN = "open"
    UNDER_REVIEW = "under_review"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"
