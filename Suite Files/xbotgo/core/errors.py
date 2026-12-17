"""Application-level exceptions; engine-specific errors are translated at adapters."""


class XbotGoError(Exception):
    """Base class for expected application errors."""


class ConfigurationError(XbotGoError):
    """The application configuration is invalid or cannot be read."""


class MediaToolError(XbotGoError):
    """A required FFmpeg-family tool is unavailable or unusable."""


class TaskCancelled(XbotGoError):
    """Raised when an operation observes a cancellation request."""


class ActiveTaskConflict(XbotGoError):
    """A conflicting task already owns the requested resource."""


class ValidationError(XbotGoError):
    """A user-supplied operation request failed validation."""
