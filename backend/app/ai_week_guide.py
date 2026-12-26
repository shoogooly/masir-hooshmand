"""Request-local scheduling hints. Never change the student's annual path or stored history."""
import re

from app.ai_preparation import normalize, as_minutes, free_slot, minimum_minutes


def weekly_guide(text, context):
    """Recognize unambiguous single-subject clauses; the full text always goes to the model."""
    stats = context["advisor_statistics"]
    days = stats["preparation"]
    subjects = set(stats["year"]["subjects"])
    subjects.update((context.get("academic_calendar") or {}).get("pace", {}))
    subjects.update(normalize(book.get("subject") or "") for book in context["available_books"])
    subjects.update(normalize(t["subject"]) for d in days for t in d["required"])
    subjects.update(["فیزیک", "شیمی", "ریاضی", "زیست", "زبان", "دینی", "ادبیات", "عربی"])
    rules = []
    for raw in re.split(r"[\n،,؛;.]+|\s+و\s+", text):
        clause = " " + normalize(raw) + " "
        names = [s for s in subjects if s and f" {s} " in clause]
        names = [s for s in names if not any(s != n and s in n for n in names)]
        if len(names) != 1 or re.search(r"کمتر|به جای|بجز|به جز|اگر|مگر|نباشد|نذار|نگذار|نذاری|نمی", clause):
            continue
        subject = names[0]
        labels = [d["day"] for d in days if re.search(
            rf" {re.escape(normalize(d['day']))}(?:ها)? ", clause)]
        weekend = " آخر هفته " in clause or " پایان هفته " in clause
        if weekend and not labels:
            labels = ["پنجشنبه", "جمعه"]
        more = " بیشتر " in clause or " بیش تر " in clause
        if not (labels or more) or not re.search(r"بیشتر|بیش تر|بذار|بگذار|قرار بده|قرار بگیرد|تمرکز|اولویت|اختصاص", clause):
            continue
        rules.append(dict(subject=subject, preferred_days=labels, increase=more))
    return rules


def prioritize_week(days, rules):
    """Annotate only this request's preparation checklist, leaving annual targets intact."""
    for day in days:
        day["advisor_focus"] = [r["subject"] for r in rules if day["day"] in r["preferred_days"]]
        day["prefer_other_day"] = [r["subject"] for r in rules if r["preferred_days"]
                                  and day["day"] not in r["preferred_days"] and not r["increase"]]


def ensure_week_focus(result, payload, days, rules, activity_type):
    """Recover a missing focus in a free slot, respecting school, exams and observed capacity."""
    for rule in rules:
        subject = rule["subject"]
        if not rule["preferred_days"]:
            continue
        candidates = [d for d in days if d["day"] in rule["preferred_days"]]
        def duration(a):
            return as_minutes(a.end_time)-as_minutes(a.start_time)
        def studied(day):
            return sum(duration(a) for a in result.activities if a.day == day["day"]
                       and not a.title.startswith(("مدرسه", "کلاس", "استراحت"))
                       and f" {subject} " in f" {normalize(a.title)} ")
        # A model-supplied longer focus already meets the request.
        current = max((studied(d) for d in candidates), default=0)
        others = [studied(d) for d in days if d not in candidates and studied(d)]
        if current and (not rule["increase"] or not others or current > sum(others)/len(others)):
            continue
        for day in sorted(candidates, key=studied, reverse=True):
            rows = [a for a in result.activities if a.day == day["day"]]
            cap = day.get("capacity", {}).get("minutes")
            load = sum(duration(a) for a in rows if not a.title.startswith(("مدرسه", "کلاس", "استراحت")))
            if len(rows) >= 10 or (cap is not None and load + (minimum_minutes(payload.instructions) or 75) > cap):
                continue
            slot = free_slot(day, rows, payload)
            if slot:
                result.activities.append(activity_type(day=day["day"], start_time=slot[0], end_time=slot[1],
                                                       title=subject+"\nمطالعه و تمرین"))
                break
