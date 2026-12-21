
import rfc8785


def canonicalize_json(data: dict) -> bytes:
    """
    Convert a JSON-compatible dictionary into
    RFC 8785 canonical JSON bytes.
    """

    if not isinstance(data, dict):
        raise TypeError("Input must be a dictionary.")

    try:
        return rfc8785.dumps(data)
    except (ValueError, TypeError) as error:
        raise ValueError(
            f"JSON canonicalization failed: {error}"
        ) from error
