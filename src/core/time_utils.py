import datetime

def get_now():
    """Return timezone-aware current UTC datetime."""
    return datetime.datetime.now(datetime.timezone.utc)

def to_iso(dt):
    """Convert datetime to ISO format string."""
    if isinstance(dt, datetime.datetime):
        return dt.isoformat()
    return dt

def diff_seconds(dt1, dt2):
    """Return difference in seconds between two datetimes."""
    return (dt1 - dt2).total_seconds()
