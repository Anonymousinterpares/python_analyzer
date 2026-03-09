from typing import Any

class PrivacySanitizer:
    """
    Scrubs sensitive data from traced function arguments BEFORE they enter the event queue.
    Critical for compliance and security in production tracing.
    """
    SENSITIVE_PARAM_NAMES = {
        "password", "passwd", "pwd", "secret", "token", "api_key",
        "apikey", "access_token", "refresh_token", "private_key",
        "ssn", "social_security", "credit_card", "card_number",
        "cvv", "pin", "auth", "authorization", "cookie", "session",
    }
    
    def sanitize_args(self, func_name: str, params: dict[str, Any]) -> dict[str, Any]:
        sanitized = {}
        for name, value in params.items():
            if name.lower() in self.SENSITIVE_PARAM_NAMES:
                sanitized[name] = "<REDACTED>"
            elif isinstance(value, str) and len(value) > 100:
                sanitized[name] = f"<str len={len(value)}>"
            else:
                sanitized[name] = self._safe_repr(value)
        return sanitized
    
    def _safe_repr(self, value: Any) -> str:
        """Type and shape only, no actual values for complex objects to avoid Memory leaks & PII."""
        if isinstance(value, (int, float, bool, type(None))):
            return repr(value)
        elif isinstance(value, str):
            return f"<str len={len(value)}>"
        elif isinstance(value, (list, tuple, set, frozenset)):
            return f"<{type(value).__name__} len={len(value)}>"
        elif isinstance(value, dict):
            return f"<dict keys={list(value.keys())[:5]}>"
        else:
            return f"<{type(value).__name__}>"
