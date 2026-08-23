"""Optional realtime composition hook for installing applications."""


def register_realtime_components() -> None:
    """Allow an installing project to register realtime providers.

    The platform does not assume a broker, websocket server, or deployment
    topology. Applications can replace this hook from their own composition
    root when they opt into realtime support.
    """
