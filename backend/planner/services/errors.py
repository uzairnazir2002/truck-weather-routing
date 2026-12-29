class PlannerError(Exception):
    """An expected failure with a message that is safe to show to the user."""

    status = 422


class UpstreamError(PlannerError):
    """A third-party service failed or refused the request."""

    status = 502
