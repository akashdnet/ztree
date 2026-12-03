import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

_PHONE_RE = re.compile(r"\b(?:\+?88)?01[3-9]\d{8}\b")
_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9\-_\.]+", re.IGNORECASE)


class PIIScrubbingFilter(logging.Filter):
    """Scrub phone numbers and bearer tokens before emitting log records (§17.1)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _scrub(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(_scrub(a) if isinstance(a, str) else a for a in record.args)
            elif isinstance(record.args, dict):
                record.args = {
                    k: (_scrub(v) if isinstance(v, str) else v) for k, v in record.args.items()
                }
        return True


def _scrub(text: str) -> str:
    text = _BEARER_RE.sub("Bearer [REDACTED]", text)
    text = _PHONE_RE.sub("[PHONE_REDACTED]", text)
    return text


def configure_logging(log_dir: str = "logs") -> None:
    """Configure root/app logger with timestamped stdout and rotating file handler."""
    root = logging.getLogger("personal_graph")
    if root.handlers:
        return

    root.setLevel(logging.INFO)
    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    pii_filter = PIIScrubbingFilter()

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(fmt)
    stream_handler.addFilter(pii_filter)
    root.addHandler(stream_handler)

    try:
        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_path / "app.log",
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setFormatter(fmt)
        file_handler.addFilter(pii_filter)
        root.addHandler(file_handler)
    except Exception:
        # Never fail startup if filesystem is read-only (e.g., restricted container)
        root.warning("Could not initialize file log handler; using stdout only.")
