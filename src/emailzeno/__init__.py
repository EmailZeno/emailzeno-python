"""Official Python client for the EmailZeno bulk SMTP email verification API."""

from .client import EmailZeno
from .errors import (
    AuthenticationError,
    EmailZenoError,
    EmailZenoTimeoutError,
    InsufficientCreditsError,
    RateLimitError,
    ServiceUnavailableError,
    ValidationError,
)
from .errors import (
    ConnectionError_ as ConnectionError,
)
from .errors import (
    PermissionError_ as PermissionError,
)
from .models import (
    BulkJob,
    DailyQuota,
    JobResultRow,
    JobStatus,
    Page,
    Plan,
    Signal,
    Usage,
    VerifyResult,
)

__version__ = "0.1.0"

__all__ = [
    "EmailZeno",
    "__version__",
    # errors
    "EmailZenoError",
    "AuthenticationError",
    "InsufficientCreditsError",
    "PermissionError",
    "ValidationError",
    "RateLimitError",
    "ServiceUnavailableError",
    "EmailZenoTimeoutError",
    "ConnectionError",
    # models
    "VerifyResult",
    "BulkJob",
    "JobStatus",
    "JobResultRow",
    "Usage",
    "Plan",
    "DailyQuota",
    "Signal",
    "Page",
]
