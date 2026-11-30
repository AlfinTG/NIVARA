from enum import StrEnum


class RootCauseCode(StrEnum):
    STAFF_SHORTAGE = "STAFF_SHORTAGE"
    PROCESS_DELAY = "PROCESS_DELAY"
    INFRA_FAULT = "INFRA_FAULT"
    RULE_CONFUSION = "RULE_CONFUSION"
    POOR_COMMUNICATION = "POOR_COMMUNICATION"
    HANDOFF_LOOP = "HANDOFF_LOOP"
    FIELD_VERIFICATION_GAP = "FIELD_VERIFICATION_GAP"
    MATERIAL_SUPPLY_GAP = "MATERIAL_SUPPLY_GAP"
    OTHER_UNCLEAR = "OTHER_UNCLEAR"


class UserRole(StrEnum):
    OFFICER = "officer"
    SUPERVISOR = "supervisor"
    ADMIN = "admin"


class ComplaintStatus(StrEnum):
    OPEN = "open"
    CLOSED = "closed"
    REOPENED = "reopened"


class ClusterStatus(StrEnum):
    NEW = "new"
    REVIEWED = "reviewed"
    ACTIONED = "actioned"
    RESOLVED = "resolved"


class InterventionStatus(StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    DROPPED = "dropped"


class ReviewDecision(StrEnum):
    ACCEPTED = "accepted"
    EDITED = "edited"
    REJECTED = "rejected"


class LanguageTag(StrEnum):
    HI = "hi"
    EN = "en"
    MIXED = "mixed"


class LocationLevel(StrEnum):
    WARD = "ward"
    BLOCK = "block"
    DISTRICT = "district"


class ClusterSource(StrEnum):
    LLM = "llm"
    RULES = "rules"


class AlertType(StrEnum):
    SPIKE = "spike"
    REPEAT_SURGE = "repeat_surge"
    FAST_CLOSE_RETURN = "fast_close_return"


class AlertSeverity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class PipelineRunStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class EmbeddingMethod(StrEnum):
    MODEL = "model"
    TFIDF = "tfidf"
