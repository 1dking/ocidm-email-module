"""Exception types used across the module.

These match OSM's shape so the extracted code reads identically.
Consumer projects may map these to HTTPException themselves or define
equivalents.
"""


class ModuleError(Exception):
    """Base class for module-defined exceptions."""


class ValidationError(ModuleError):
    """Bad input — typically rendered as HTTP 400."""


class NotFoundError(ModuleError):
    """Resource not found — typically rendered as HTTP 404."""

    def __init__(self, resource: str, identifier: str):
        self.resource = resource
        self.identifier = identifier
        super().__init__(f"{resource} not found: {identifier}")


class RateLimitError(ModuleError):
    """Rate limit exceeded — typically rendered as HTTP 429."""
