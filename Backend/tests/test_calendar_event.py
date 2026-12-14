from datetime import datetime
from services.google_calendar_service import GoogleCalendar


def test_event_times_are_full_rfc3339():
    """Google answers 400 Bad Request to a time without seconds ("2026-12-15T10:00")."""
    sent = {}
    cal = GoogleCalendar("refresh", "Asia/Jerusalem")
    cal._call = lambda method, path, body=None: sent.update(body) or {"id": "ev1"}
    assert cal.create_event("Haircut - Dana", "Phone: 050", datetime(2026, 12, 15, 10, 0), datetime(2026, 12, 15, 10, 30)) == "ev1"
    assert sent["start"] == {"dateTime": "2026-12-15T10:00:00", "timeZone": "Asia/Jerusalem"}
    assert sent["end"]["dateTime"] == "2026-12-15T10:30:00"
