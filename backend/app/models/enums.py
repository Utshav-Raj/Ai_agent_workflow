from enum import Enum


class UserRole(str, Enum):
    general_user = "general_user"
    admin = "admin"


class TaskStatus(str, Enum):
    pending = "pending"
    queued = "queued"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class OtpPurpose(str, Enum):
    login = "login"


class DeliveryStatus(str, Enum):
    pending = "pending"
    sent = "sent"
    failed = "failed"


class ScheduledTaskStatus(str, Enum):
    scheduled = "scheduled"
    completed = "completed"
    cancelled = "cancelled"
