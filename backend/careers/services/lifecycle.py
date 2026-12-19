"""Conservative job lifecycle: retain records for saved jobs and resume history."""
import re
from datetime import datetime, date, time, timedelta, timezone
def deadline(value):
    if not value: return None
    try:
        if isinstance(value,(int,float)) or str(value).isdigit():
            n=int(value); return datetime.fromtimestamp(n/1000 if n>1e11 else n,tz=timezone.utc)
        s=str(value).strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}",s):
            return datetime.combine(date.fromisoformat(s),time.max,tzinfo=timezone.utc)
        d=datetime.fromisoformat(s.replace("Z","+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (ValueError,OverflowError,OSError,TypeError): return None
def active_filter(now):
    from django.db.models import Q
    return Q(is_active=True)&(Q(expires_at__gt=now)|Q(expires_at__isnull=True,last_seen__gte=now-timedelta(days=3))&(Q(posted__isnull=True)|Q(posted__gte=now-timedelta(days=30))))
