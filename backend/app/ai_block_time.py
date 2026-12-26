"""Duration policy for editable AI drafts, independent of the model's arithmetic."""

import json
from collections import defaultdict
from statistics import median

from fastapi import HTTPException

from app.ai_preparation import as_minutes, clock, reserved_times, FIXED, minimum_minutes, normalize
from app.study_reporting import WEEKDAY_LABELS, schedule_date


def add_block_history(checklist, plans, advisor_id, target):
    """Use up to four previous publications, newest first, counting each date once."""
    seen = set()
    samples = defaultdict(list)
    labels = {normalize(label).replace(" ", ""): label for label in WEEKDAY_LABELS}
    used = 0
    for plan in plans:
        if plan.advisor_id != advisor_id or plan.status != "published":
            continue
        durations = defaultdict(list)
        for activity in plan.activities:
            durations[activity.day]  # Keep a day containing only fixed commitments.
            if any((v or "").strip().startswith(FIXED) for v in (activity.title, activity.subject)):
                continue
            if 0 < activity.planned_minutes <= 1440:
                durations[activity.day].append(activity.planned_minutes)
        days = json.loads(plan.schedule_days_json or "[]")
        if not days:
            days = [{"key": key} for key in durations]
        included = False
        for day in days:
            key = day.get("key") or day.get("label")
            date = schedule_date(day.get("date"))
            if date:
                if date >= target or date in seen:
                    continue
                seen.add(date)
                label = WEEKDAY_LABELS[date.weekday()]
            else:
                label = labels.get(normalize(day.get("label") or key or "").replace(" ", ""))
                if not label:
                    continue
            samples[label].append(durations.get(key, []))
            included = True
        if included:
            used += 1
            if used == 4:
                break
    all_lengths = [m for weeks in samples.values() for blocks in weeks for m in blocks]
    overall = median(all_lengths) if len(all_lengths) >= 3 else None
    for day in checklist:
        weeks = samples.get(day["day"])
        if not weeks:
            continue
        lengths = [m for blocks in weeks for m in blocks]
        # A median stays stable even if a school day was recorded as study.
        # Sparse weekdays borrow the student's baseline from the same publications.
        center = median(lengths) if len(lengths) >= 3 else overall
        if center:
            clean_weeks = []
            for blocks in weeks:
                kept = [m for m in blocks if center / 3 <= m <= center * 2.5]
                # A day with only anomalous records is unknown, not a rest day.
                if kept or not blocks:
                    clean_weeks.append(kept)
            if not clean_weeks:
                continue
            weeks = clean_weeks
            lengths = [m for blocks in weeks for m in blocks]
        history = day["recent_blocks"] = dict(
            samples=len(weeks), mean_count=round(len(lengths)/len(weeks), 2),
            mean_minutes=round(sum(lengths)/len(lengths)) if lengths else None)
        if lengths:
            history.update(shortest=min(lengths), typical=round(median(lengths)))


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
        history = day.get("recent_blocks", {})
        typical = history.get("typical") or history.get("mean_minutes") or 105
        floor = history.get("shortest") or 0
        preferred = max(floor, 30, 5 * round(typical / 5))
        targets = [minimum] if minimum else [preferred] + [
            n for n in (105, 90, 75, 60, 45, 30) if floor < n < preferred]
        if floor and not minimum and floor < preferred:
            targets.append(floor)
        fitted = None
        for target in targets:
            lengths = [max(target, length) for length in original]
            if not minimum and cap is not None and sum(lengths) > max(cap,sum(original)):
                if not floor:
                    continue
                # Keep as many typical blocks as the budget allows without
                # cutting a block below the shortest historical duration.
                remaining = max(cap, sum(original)) - sum(lengths)
                for i in sorted(range(len(rows)), key=original.__getitem__):
                    reduction = min(-remaining, lengths[i] - max(original[i], floor))
                    lengths[i] -= reduction
                    remaining += reduction
                    if remaining >= 0:
                        break
                if remaining < 0:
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
