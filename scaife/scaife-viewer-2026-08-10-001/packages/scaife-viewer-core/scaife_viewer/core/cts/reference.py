from MyCapytain.common.reference import URN as BaseURN

from .exceptions import InvalidURN


class URN(BaseURN):
    """MyCapytain's URN, hashable, and raising InvalidURN for a string that is not a
    CTS URN. MyCapytain raises ValueError ("URN is empty") or IndexError for one; no view
    caught those, so /reader/garbage/ and every API route given such a string was a 500.
    InvalidURN is what the views already handle (sv_pdl.middleware.InvalidURNMiddleware
    turns the ones they let through into a 404)."""

    def __init__(self, urn):
        try:
            super().__init__(urn)
        except (ValueError, IndexError) as e:
            raise InvalidURN(f"{urn!r} is not a CTS URN") from e

    def __hash__(self):
        return hash(str(self))
