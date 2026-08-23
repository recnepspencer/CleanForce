"""Framework-free request-admission failures shared by compiler and adapter."""


class RequestBindingError(ValueError):
    """The transport could not construct the declared request contract."""

    def __init__(self, message: str, *, problem: object | None = None) -> None:
        super().__init__(message)
        self.problem = problem


class RequestPayloadTooLarge(RequestBindingError):
    """A bounded request part exceeded the compiled maximum."""


class RequestMediaTypeUnsupported(RequestBindingError):
    """A request part used a media type the edge did not admit."""


__all__ = [
    "RequestBindingError",
    "RequestMediaTypeUnsupported",
    "RequestPayloadTooLarge",
]
