"""Model provider interface. Only the offline fake exists before Milestone 3."""

from .base import BudgetExceeded, ModelAdapter, ModelClient, ModelOutputError, ModelRequest
from .fake import FAKE_LABEL, OfflineFakeModel

__all__ = [
    "BudgetExceeded",
    "ModelAdapter",
    "FAKE_LABEL",
    "ModelClient",
    "ModelOutputError",
    "ModelRequest",
    "OfflineFakeModel",
]
