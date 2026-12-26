"""Duration policy for editable AI drafts, independent of the model's arithmetic."""

from fastapi import HTTPException

from app.ai_preparation import as_minutes, clock, reserved_times, FIXED, minimum_minutes


def windows(day, fixed, payload):
    lower, upper = as_minutes(payload.day_start_time), as_minutes(payload.day_end_time)
    blocked = reserved_times(day, payload) + [(as_minutes(a.start_time), as_minutes(a.end_time)) for a in fixed]
    gaps = []
    for left, right in sorted(blocked) + [(upper,upper)]:
        if min(upper, left) > lower:
            gaps.append((lower, min(upper, left)))
        lower = max(lower, right)
    return gaps


def fit(rows, gaps, lengths, pause):
    """Compute latest feasible starts backwards, then keep original starts where possible."""
    latest = []
    end = gaps[-1][1] if gaps else 0
    for length in reversed(lengths):
        start = next((min(right,end)-length for left,right in reversed(gaps)
                      if min(right,end)-length >= left), None)
        if start is None:
            return None
        latest.append(start)
        end = start-pause
    result = []
    cursor = 0
    for row, length, limit in zip(rows, lengths, reversed(latest)):
        wanted = as_minutes(row.start_time)
        choices = [(max(cursor,left), min(right-length,limit)) for left,right in gaps]
        start = min((max(lo,min(wanted,hi)) for lo,hi in choices if lo<=hi),
                    key=lambda s: abs(s-wanted))
        result.append((clock(start), clock(start+length)))
        cursor = start+length+pause
    return result


def enforce_durations(result, payload, checklist):
    minimum = minimum_minutes(payload.instructions)
    for day in checklist:
        activities = [a for a in result.activities if a.day == day["day"]]
        fixed = [a for a in activities if a.title.startswith(FIXED)]
        rows = sorted((a for a in activities if a not in fixed), key=lambda a:a.start_time)
        if not rows:
            continue
        gaps = windows(day, fixed, payload)
        original = [as_minutes(a.end_time)-as_minutes(a.start_time) for a in rows]
        cap = day.get("capacity", {}).get("minutes")
        # A specific minimum is binding. Otherwise prefer 105 minutes, keeping
        # shorter blocks only when the day or the observed workload requires it.
        targets = [minimum] if minimum else [105, 90, 75, 60, 45, 30]
        fitted = None
        for target in targets:
            lengths = [max(target, length) for length in original]
            if not minimum and cap is not None and sum(lengths) > max(cap,sum(original)):
                continue
            fitted = fit(rows, gaps, lengths, 10)
            if not fitted and minimum:
                fitted = fit(rows, gaps, lengths, 0)
                if not fitted:
                    # Use the requested minimum before declaring a day impossible.
                    lengths = [minimum]*len(rows)
                    fitted = fit(rows, gaps, lengths, 10) or fit(rows, gaps, lengths, 0)
            if fitted:
                break
        if fitted:
            for row, (start,end) in zip(rows, fitted):
                row.start_time, row.end_time = start,end
        elif minimum:
            raise HTTPException(422, f"در {day['day']} برای {len(rows)} بازهٔ حداقل {minimum} دقیقه‌ای زمان آزاد کافی نیست. تعداد بازه‌ها یا ساعت‌های روز را تغییر دهید.")
