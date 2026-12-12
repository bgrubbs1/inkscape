"""The result shape every tool returns.

One shape, everywhere: `success` is always present, so a caller never has to guess
whether a payload means "it worked". Failure carries `error`; success carries
`message` plus whatever the tool wants to report.
"""


def ok(message, **data):
    """A successful result. Extra keyword data is merged into the payload."""
    return {"success": True, "message": message, **data}


def fail(message, **data):
    """A failed result.

    House rule: the message says what went wrong AND names the call that fixes it.
    The caller is usually a model that will act on this text, so a bare
    "operation failed" wastes the only chance to recover.
    """
    return {"success": False, "error": message, **data}


def requires(module, name):
    """Guard for an optional engine that failed to import.

    Returns a failure result when the engine is missing, otherwise None, so a
    handler can start with:

        guard = requires(ENGINE, "optimize")
        if guard:
            return guard
    """
    if module is None:
        return fail(f"the '{name}' engine failed to import, so this tool is "
                    f"unavailable. Run server_info operation='diagnostics' for the "
                    f"import error.")
    return None
