"""Annual pacing and source selection for the editable weekly draft."""
import re
from collections import defaultdict
from datetime import timedelta

import jdatetime

from app.ai_preparation import as_minutes, free_slot, minimum_minutes, normalize, FIXED


def rank_topics(calendar, year, target, assigned, done):
    """Keep ordered leaves, inheriting parent deadlines unless explicitly dated."""
    parents = {n.get("parent_id") for n in calendar["nodes"]}
    deadlines, groups = {}, defaultdict(list)
    for n in calendar["nodes"] + calendar["items"]:
        deadline = deadlines.get(n.get("parent_id"))
        if n.get("month"):
            month = n["month"]
            y = year + (month < 7)
            day = min(n["day"], 29) if month == 12 and not jdatetime.date(y, 1, 1).isleap() else n["day"]
            deadline = jdatetime.date(y, month, day).togregorian()
        if n.get("id"):
            deadlines[n["id"]] = deadline
            if n["id"] in parents:
                continue
        groups[normalize(n["subject"])].append((n, deadline))

    first = jdatetime.date(year, 7, 1).togregorian()
    mid = jdatetime.date(year, 11, 1).togregorian()
    end = jdatetime.date(year+1, 4, 1).togregorian()
    ranked = {}
    for subject, rows in groups.items():
        split = (len(rows)+1)//2
        queue = []
        for i, (n, deadline) in enumerate(rows):
            left, right, index, size = ((first, mid, i, split) if i < split else
                                       (mid, end, i-split, len(rows)-split))
            due = deadline or left + timedelta(days=(right-left).days*(index+1)//size-1)
            key = n.get("id")
            status = "reported" if key in done else "assigned" if key in assigned else "new"
            row = dict(n, target_date=jdatetime.date.fromgregorian(date=due).strftime("%Y/%m/%d"),
                       days_left=(due-target).days, hard_deadline=bool(deadline), progress=status)
            urgent = deadline and due <= target + timedelta(days=13)
            window = due - timedelta(days=14) if deadline else left + timedelta(days=(right-left).days*index//size)
            row["in_scope"] = window <= target + timedelta(days=6)
            signal = n.get("year", {}).get("signal")
            priority = (signal == "strong", not urgent, not row["in_scope"], status == "reported" and
                        signal != "needs_practice", status == "assigned", due)
            queue.append((priority, row))
        ranked[subject] = [row for _, row in sorted(queue, key=lambda x: x[0])]
    return ranked


def weekly_curriculum(calendar, year, target):
    if not calendar:
        return {}
    assigned = {n["id"] for n in calendar["nodes"] if n.get("year")}
    done = {n["id"] for n in calendar["nodes"] if n.get("year", {}).get("done")}
    ranked = rank_topics(calendar, year, target, assigned, done)
    # Interleave subjects so a large first subject cannot crowd out later ones.
    shortlist = [rows[i] for i in range(12) for rows in ranked.values() if i < len(rows)][:120]
    calendar["nodes"] = [row for row in shortlist if "id" in row]
    calendar["items"] = [row for row in shortlist if "id" not in row]
    calendar["remaining_by_subject"] = {s: sum(r["progress"] != "reported" for r in rows)
                                        for s, rows in ranked.items()}
    calendar["pace"] = {}
    for subject, rows in ranked.items():
        remaining = [r for r in rows if r["progress"] != "reported"]
        days = max((r["days_left"] for r in remaining), default=0)
        calendar["pace"][subject] = dict(total=len(rows), remaining=len(remaining),
            due_this_week=sum(r["days_left"] < 7 for r in remaining),
            needs_practice=sum(r.get("year", {}).get("signal") == "needs_practice" for r in rows),
            strong=sum(r.get("year", {}).get("signal") == "strong" for r in rows),
            topics_per_week=round(7*len(remaining)/max(7,days+1), 2))
    for i, row in enumerate(calendar["nodes"], 1):
        row["draft_ref"] = f"C{i}"
    return ranked


def mentions(text, name):
    return bool(name) and f" {normalize(name)} " in f" {normalize(text)} "


def topic_name(row):
    return row.get("title") or row.get("topics", "")


def apply_sources(activities, books, ranked, allowed, references):
    topics = {t["id"]: (b, t) for b in books for t in b["topics"]}
    nodes = {r["id"]: r for rows in ranked.values() for r in rows if r.get("id") in allowed}
    codes = {r["draft_ref"]: k for k, r in nodes.items() if "draft_ref" in r}
    subjects = sorted(set(ranked) | {normalize(b["subject"] or "") for b in books}, key=len, reverse=True)
    used = set()
    for a in activities:
        ids = list(dict.fromkeys(codes.get(k, k) for k in a.calendar_topic_ids if codes.get(k, k) in nodes))
        source = topics.get(references.get(a.book_topic_id, a.book_topic_id))
        subject = next((s for s in subjects if mentions(a.title, s)), "")
        if not subject and ids:
            subject = normalize(nodes[ids[0]]["subject"])
        if source:
            book_subject = normalize(source[0]["subject"] or "")
            if subject and book_subject and subject != book_subject:
                source = None
            else:
                subject = subject or book_subject
        ids = [k for k in ids if normalize(nodes[k]["subject"]) == subject]
        rows = [r for r in ranked.get(subject, []) if not r.get("id") or r["id"] in nodes]
        options = [(b,t) for b,t in topics.values() if subject and normalize(b["subject"] or "") == subject]
        if not source and not ids:
            source = next(((b,t) for b,t in options if mentions(a.title, t["title"])), None)
        if source:
            linked = source[1].get("calendar_topic_id")
            if linked and linked not in nodes:
                source = None
            elif linked:
                ids = [linked] + [k for k in ids if k != linked][:19]
        row = nodes[ids[0]] if ids else next((r for r in rows if mentions(a.title, topic_name(r))), None)
        if not row and source:
            row = next((r for r in rows if normalize(topic_name(r)) == normalize(source[1]["title"])), None)
        if not row and not source and not a.title.startswith(("مدرسه", "کلاس", "استراحت", "حضور در مدرسه")):
            row = next((r for r in rows if (subject, topic_name(r)) not in used), rows[0] if rows else None)
        if not source and not row and options and not a.title.startswith(("مدرسه", "کلاس", "استراحت", "حضور در مدرسه")):
            usable = [(b,t) for b,t in options if not t.get("calendar_topic_id")]
            source = min(usable, key=lambda pair: pair[1].get("assigned_count", 0), default=None)
        if row:
            used.add((subject, topic_name(row)))
            if row.get("id") and not ids:
                ids = [row["id"]]
            if not source:
                source = next(((b,t) for b,t in options if
                               (t.get("calendar_topic_id") and t["calendar_topic_id"] in ids) or
                               (not t.get("calendar_topic_id") and normalize(t["title"]) == normalize(topic_name(row)))), None)
        a.calendar_topic_ids = ids
        count = a.book_question_count
        had_ref = bool(a.book_topic_id or count)
        a.book_topic_id, a.book_question_count = "", 0
        if source and count:
            book, topic = source
            a.book_topic_id, a.book_question_count = topic["id"], count
            kind = "تست" if topic["question_type"] == "test" else "سؤال تشریحی"
            name = " ".join(filter(None, (topic["title"], topic.get("subtitle"))))
            a.title = f"{book['subject'] or subject}\n{name}\nحل {count} {kind}، {book['title']}".strip()[:180]
        elif row or source or had_ref or "از کتاب" in a.title:
            # No allocation: preserve the exercise target as text, never invent a book.
            clean = re.split(r"(?:از\s+)?کتاب|منبع[:：]", a.title)[0].strip(" ،\n")
            name = source[1]["title"] if source else topic_name(row) if row else ""
            if count:
                clean = f"{subject or clean}\nحل {count} سؤال"
            elif not source and row and not mentions(clean, subject):
                clean = f"مطالعه {row['subject']}"
            if name and not mentions(clean, name):
                clean = clean.replace("\n", " ", max(0, clean.count("\n")-1)) + "\n" + name
            a.title = (clean.strip() or subject or "مطالعه و تمرین")[:180]

def fill_missing_subjects(result, payload, checklist, ranked, allowed, activity_type):
    """Offer one catch-up slot per omitted, active subject within the existing day limits."""
    by_day = {d["day"]: [a for a in result.activities if a.day == d["day"]] for d in checklist}
    pending = []
    for subject, rows in ranked.items():
        if any(mentions(a.title, subject) and not a.title.startswith(("مدرسه", "کلاس", "استراحت"))
               for a in result.activities):
            continue
        row = next((r for r in rows if r["in_scope"] and r["progress"] != "reported"
                    and (not r.get("id") or r["id"] in allowed)), None)
        if row:
            pending.append(row)
    for row in sorted(pending, key=lambda r: r["target_date"]):
        # Keep rest days empty. Prefer a lighter day before the deadline.
        def priority(day):
            activities = by_day[day["day"]]
            subject = normalize(row["subject"])
            typical = day.get("recent_blocks", {}).get("mean_count")
            count = sum(not a.title.startswith(FIXED) for a in activities)
            return (subject not in day.get("advisor_focus", []), subject in day.get("prefer_other_day", []),
                    day["date"] >= row["target_date"], typical is not None and count >= typical, len(activities))
        for day in sorted(checklist, key=priority):
            rows = by_day[day["day"]]
            capacity = day.get("capacity", {}).get("minutes")
            load = sum(as_minutes(a.end_time)-as_minutes(a.start_time) for a in rows
                       if not a.title.startswith(("مدرسه", "کلاس", "استراحت")))
            if not load or len(rows) >= 10 or (capacity is not None and load + (minimum_minutes(payload.instructions) or 75) > capacity):
                continue
            slot = free_slot(day, rows, payload)
            if slot:
                title = f"مطالعه {row['subject']}\n{topic_name(row)}"
                a = activity_type(day=day["day"], title="\n".join(title.splitlines()[:3])[:180],
                                  calendar_topic_ids=[row["id"]] if row.get("id") else [],
                                  start_time=slot[0], end_time=slot[1])
                result.activities.append(a)
                rows.append(a)
                break
    order = {day["day"]: i for i, day in enumerate(checklist)}
    result.activities.sort(key=lambda a: (order[a.day], a.start_time))
