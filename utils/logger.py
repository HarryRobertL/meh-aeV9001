
import datetime
import os
from typing import Callable, Dict, List

_subscribers: List[Callable[[Dict[str, str]], None]] = []


def register_log_subscriber(callback: Callable[[Dict[str, str]], None]) -> None:
    if callback not in _subscribers:
        _subscribers.append(callback)


def unregister_log_subscriber(callback: Callable[[Dict[str, str]], None]) -> None:
    if callback in _subscribers:
        _subscribers.remove(callback)


def log_event(event_type, message):
    timestamp = datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
    log_line = f"[{timestamp}] [{event_type}] {message}"
    print(log_line)  # You can also send this to a database or file
    write_to_file(log_line)
    _notify_subscribers(
        {
            "timestamp": timestamp,
            "event_type": str(event_type),
            "message": str(message),
            "line": log_line,
        }
    )


def _notify_subscribers(event: Dict[str, str]) -> None:
    for callback in list(_subscribers):
        try:
            callback(event)
        except Exception:
            # Never break logging because of subscriber errors.
            continue


def write_to_file(log_line):
    log_dir = "logs"
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, "arbitrax_engine.log")
    with open(log_file, "a") as f:
        f.write(log_line + "\n")
