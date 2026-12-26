"""Build the dated preparation checklist and reconcile the editable AI draft."""
import json
import re
from collections import defaultdict
from datetime import timedelta

from app.advisor_statistics import jalali
from app.study_reporting import WEEKDAY_LABELS


def normalize(text):
    return " ".join(re.sub(r"[^\w]+", " ", text.translate(str.maketrans("يك", "یک"))).split())


def preparation(profile, exams, start):
    schedule = profile.get("school_schedule", {})
    extras = profile.get("extra_classes", {})
    result = []
    for offset in range(7):
        day = start + timedelta(days=offset)
        name = WEEKDAY_LABELS[day.weekday()]
        tomorrow = WEEKDAY_LABELS[(day.weekday()+1)%7]
        try:
            details = json.loads(extras.get(name+":details", "{}"))
        except (ValueError, TypeError):
            details = {}
        if not isinstance(details, dict):
            details = {}
        busy = []
        if any(s.strip() for s in schedule.get(name, [])):
            busy.append((details.get("start") or "08:00", details.get("end") or "14:00"))
        classes = details.get("classes")
        for lesson in classes if isinstance(classes, list) else []:
            if isinstance(lesson, dict) and lesson.get("start") and lesson.get("end"):
                busy.append((lesson["start"], lesson["end"]))
        tasks = defaultdict(dict)
        for exam in exams:
            if jalali(day) in exam["preparation_dates"]:
                subject = exam["subject"].removeprefix("امتحان ").strip() or exam["subject"]
                tasks[normalize(subject)].update(subject=subject, exam=exam["exam_date"])
        for lesson in schedule.get(tomorrow, []):
            if normalize(lesson):
                task = tasks[normalize(lesson)]
                task.setdefault("subject", lesson.strip())
                task["school_tomorrow"] = True
        busy = [(left,right) for left,right in busy if valid_time(left) and valid_time(right)
                and as_minutes(left)<as_minutes(right)]
        result.append(dict(day=name, date=jalali(day), tomorrow=tomorrow, busy=busy, required=list(tasks.values())))
    return result


def clock(minutes):
    return f"{minutes//60:02}:{minutes%60:02}"


def as_minutes(text):
    h, m = map(int, text.split(":"))
    return 60*h+m


def valid_time(value):
    return isinstance(value, str) and re.fullmatch(r"(?:(?:[01]?\d|2[0-3]):[0-5]\d|24:00)", value)


def conflicts(activity, day):
    return any(as_minutes(activity.start_time)<as_minutes(right) and as_minutes(activity.end_time)>as_minutes(left)
               for left,right in day["busy"])


FIXED = ("مدرسه", "کلاس", "استراحت", "حضور در مدرسه", "شرکت در کلاس")


def minimum_minutes(instructions):
    text = instructions.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩يك‌", "01234567890123456789یک "))
    numbers = {"یک":1, "یه":1, "دو":2, "سه":3, "چهار":4, "پنج":5, "نود":90, "شصت":60,
               "هفتاد و پنج":75, "صد و بیست":120, "صد و پنج":105, "سی":30, "چهل و پنج":45}
    for clause in re.split(r"[\n،,؛!؟]", text):
        if not re.search(r"بازه|پارت|جلسه", clause):
            continue
        if not re.search(r"حد\s*اقل|کمتر\s*از|کمتر\s*نباش|کوتاه\s*تر\s*از|دست\s*کم", clause):
            continue
        if "استراحت" in clause and "مطالعه" not in clause:
            continue
        clause = re.sub(r"\s+", " ", clause)
        for word, value in numbers.items():
            clause = re.sub(rf"\b{word}\b", str(value), clause)
        clause = re.sub(r"(\d+)\s*و\s*نیم\s*ساعت", r"\1.5 ساعت", clause)
        match = re.search(r"(\d{1,3}(?:[.٫/]\d+)?)\s*(ساعت|دقیقه)(?:\s*و?\s*(نیم|ربع|\d+\s*دقیقه))?", clause)
        if match:
            amount, unit, extra = match.groups()
            value = float(re.sub("[٫/]", ".", amount))
            if unit == "ساعت":
                value *= 60
                if extra:
                    value += 30 if extra == "نیم" else 15 if extra == "ربع" else int(extra.replace("دقیقه", ""))
            return round(value)
        match = re.search(r"\b(\d{1,2}):([0-5]\d)\b", clause)
        if match:
            return as_minutes(match[0])
    return None


def reserved_times(day, payload):
    busy = list(day["busy"])
    # Preserve explicit time ranges in the advisor's instructions, including rest.
    busy += re.findall(r"(\d{1,2}(?::\d{2})?)\s*(?:تا|[-–])\s*(\d{1,2}(?::\d{2})?)", payload.instructions)
    intervals = []
    for left, right in busy:
        try:
            left, right = (as_minutes(s) if ":" in s else int(s)*60 for s in (left,right))
        except (ValueError, TypeError):
            continue
        if left < right:
            intervals.append((left,right))
    return intervals


def free_slot(day, rows, payload, duration=None):
    lower, upper = as_minutes(payload.day_start_time), as_minutes(payload.day_end_time)
    busy = reserved_times(day, payload) + [(as_minutes(a.start_time), as_minutes(a.end_time)) for a in rows]
    intervals = [(left-10,right+10) for left,right in busy]
    minimum = duration or minimum_minutes(payload.instructions) or 75
    gaps = []
    for left, right in sorted(intervals)+[(upper,upper)]:
        if min(upper,left)-lower >= minimum:
            gaps.append((lower, min(upper,left)))
        lower = max(lower,right)
    if not gaps:
        return None
    start, end = max(gaps, key=lambda gap:gap[1]-gap[0])
    # Prefer after-school preparation without consuming the entire gap.
    if start < 15*60 <= end-minimum:
        start = 15*60
    return clock(start), clock(start+minimum)


def reconcile(result, payload, checklist, exams, activity_type):
    warnings = []
    first = [e["subject"] for e in exams if e["days_from_start"]==0]
    if first:
        warnings.append("امتحان روز اول است و در این برنامه فرصتی برای آمادگی قبلی نیست: "+"، ".join(first))
    for day in checklist:
        rows = [a for a in result.activities if a.day==day["day"]]
        # A lesson in school is not independent preparation. Move overlapping
        # study blocks without shortening them or overwriting book allocations.
        fixed = FIXED
        for activity in rows:
            if activity.title.startswith(fixed) or not conflicts(activity, day):
                continue
            duration = as_minutes(activity.end_time)-as_minutes(activity.start_time)
            slot = free_slot(day, [a for a in rows if a is not activity], payload, duration)
            if slot:
                activity.start_time, activity.end_time = slot
            else:
                warnings.append(day["date"]+"، تداخل با مدرسه یا کلاس، نیازمند جابه‌جایی: "+activity.title[:80])
        missing = []
        for task in day["required"]:
            subject = task["subject"]
            key = " "+normalize(subject)+" "
            if any(key in " "+normalize(a.title)+" " and not a.title.startswith(fixed) and not conflicts(a,day)
                   for a in rows):
                continue
            duration = task.get("suggested_minutes")
            slot = None
            if len(rows) < 10:
                slot = free_slot(day, rows, payload)
            if not slot:
                missing.append(subject)
                continue
            purpose = "آمادگی امتحان "+task["exam"] if task.get("exam") else "آمادگی برای مدرسه فردا"
            if task.get("exam") and task.get("school_tomorrow"):
                purpose += " و مدرسه فردا"
            if task.get("suggested_questions") and duration:
                count = task["suggested_questions"]
                purpose += f" و حل {count} سؤال"
            activity = activity_type(day=day["day"], title=(subject+"\n"+purpose)[:180],
                                     start_time=slot[0], end_time=slot[1])
            rows.append(activity)
            result.activities.append(activity)
        if missing:
            warnings.append(day["day"]+" "+day["date"]+"، زمان کافی برای آمادگی پیدا نشد: "+"، ".join(missing))
    if warnings:
        result.cautions = result.cautions[:7]+["\n".join(result.cautions[7:]+warnings)]
    order = {d["day"]:i for i,d in enumerate(checklist)}
    result.activities.sort(key=lambda a:(order[a.day],a.start_time))
