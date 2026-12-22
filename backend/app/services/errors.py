"""One error type for every rule the commerce services enforce.

`code` is stable and machine-readable; `message` is for people (and the LLM).
"""


# One error type for every "you cannot do that".
class CommerceError(Exception):
    def __init__(self, code: str, message: str, status: int = 409):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status  # HTTP status used by the REST API
