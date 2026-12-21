"""Errors that are part of the public interface (SPEC Appendix N.2)."""


class SetupError(Exception):
    """A setup error of SPEC Appendix E: raised before any chat request (exit code 3)."""
