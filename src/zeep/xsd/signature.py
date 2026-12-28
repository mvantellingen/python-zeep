"""
zeep.xsd.signature
~~~~~~~~~~~~~~~~~~

Limit the size of the signatures of types and elements.

Anonymous types are written out in the signature, for every element which uses
them. When such types are nested via groups the size of the signature can be
exponential, or infinite if the type is recursive.

"""

import functools
import threading

# The maximum number of characters which are generated for anonymous types within
# one signature. The remaining anonymous types are abbreviated.
MAX_ANONYMOUS_TYPES_SIZE = 1_000_000

ABBREVIATION = "..."


class _State(threading.local):
    depth = 0
    size = 0
    active: frozenset = frozenset()


_state = _State()


def signature_scope(func):
    """Share the limits between all nested signature() calls."""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        if _state.depth == 0:
            _state.size = 0
        _state.depth += 1
        try:
            return func(*args, **kwargs)
        finally:
            _state.depth -= 1

    return wrapper


def anonymous_type_signature(xsd_type, schema):
    """Return the signature of the content of the anonymous complex type.

    This is abbreviated if the type is part of itself or when the signature
    becomes too large.

    """
    key = id(xsd_type)
    active = _state.active
    if key in active or _state.size > MAX_ANONYMOUS_TYPES_SIZE:
        return ABBREVIATION

    size = _state.size
    _state.active = active | {key}
    try:
        value = xsd_type.signature(schema, standalone=False)
    finally:
        _state.active = active
    # The value includes the nested types, which are already counted
    _state.size = max(_state.size, size + len(value))
    return value
