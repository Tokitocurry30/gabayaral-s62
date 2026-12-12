"""Omit query parameters from Django's development-server access log."""
import logging


class AccessLogFilter(logging.Filter):
    def filter(self, record):
        # WSGIRequestHandler logs (request line, status, size).
        if isinstance(record.args, tuple) and record.args and isinstance(record.args[0], str):
            parts = record.args[0].split(" ", 2)
            if len(parts) == 3 and parts[2].startswith("HTTP/") and "?" in parts[1]:
                parts[1] = parts[1].partition("?")[0]
                record.args = (" ".join(parts), *record.args[1:])
        return True


class HttpFailureFormatter(logging.Formatter):
    def format(self, record):
        return f"GabayAral HTTP failure {getattr(record, 'status_code', 500)}"
