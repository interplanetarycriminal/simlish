"""retarget: body motion onto a target rig, with measured evidence. See ../README.md."""
TOOL_VERSION = "1.0.0"


class BadInput(Exception):
    """A file or spec that cannot be used: exit code 3."""
