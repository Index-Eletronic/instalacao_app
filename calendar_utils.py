from datetime import date, timedelta

def is_business_day(d: date) -> bool:
    return d.weekday() < 5  # 0=seg ... 4=sex

def add_business_days(start: date, days: int) -> date:
    d = start
    step = 1 if days >= 0 else -1
    remaining = abs(days)
    while remaining > 0:
        d = d + timedelta(days=step)
        if is_business_day(d):
            remaining -= 1
    return d

def next_business_days(start: date, n: int):
    """Inclui o próprio start se ele for útil."""
    out = []
    d = start
    while len(out) < n:
        if is_business_day(d):
            out.append(d)
        d = d + timedelta(days=1)
    return out