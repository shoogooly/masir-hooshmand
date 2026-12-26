"""Compact only the model-facing copy. Database records and API responses stay unchanged."""
import json
from copy import deepcopy


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def clean(value):
    if isinstance(value, dict):
        return {k:v for k,item in value.items() if (v := clean(item)) not in (None, "", [], {})}
    if isinstance(value, list):
        return [clean(v) for v in value]
    return value


def table(rows):
    """Factor constant fields once and name remaining columns once, keeping zero vs unknown."""
    if len(rows) < 2:
        return rows
    common = {k:v for k,v in rows[0].items() if all(r.get(k)==v for r in rows[1:])}
    columns = list(dict.fromkeys(k for r in rows for k in r if k not in common))
    if not columns:
        return rows
    packed = {"columns":columns, "rows":[[r.get(k) for k in columns] for r in rows]}
    if common:
        packed["shared"] = common
    return packed if len(encode(packed)) < len(encode(rows)) else rows


def compact_materials(context):
    refs = {}
    calendar = context.get("academic_calendar") or {}
    for index,node in enumerate(calendar.get("nodes", []), 1):
        key = node.pop("id", None)
        if key:
            refs[key] = node.setdefault("draft_ref", f"C{index}")
        for field in ("parent_id","academic_year_order","jalali_year_this_cycle",
                      "jalali_year_for_requested_week","month","day"):
            node.pop(field, None)  # target_date already includes the Jalali year.
    for field in ("id","designer","recurrence","remaining_by_subject"):
        calendar.pop(field, None)
    number = 0
    for book in context.get("available_books", []):
        for field in ("id","created_for_student_id","owned","active"):
            book.pop(field, None)
        for topic in book["topics"]:
            key = topic.pop("id", None)
            number += 1
            if key:
                refs[key] = topic.setdefault("draft_ref", f"B{number}")
            link = refs.get(topic.pop("calendar_topic_id", None))
            if link:
                topic["calendar_ref"] = link
            # Stock, assignments, repetitions, actual practice and current availability remain distinct.
            if topic.get("completed") == topic.get("reported_questions"):
                topic.pop("completed", None)
    return refs


def compact_plan(plan, refs):
    plan.pop("id", None)
    for activity in plan.get("activities", []):
        activity.pop("id", None)
        activity["calendar_topic_ids"] = [refs[k] for k in activity.get("calendar_topic_ids",[]) if k in refs]
        report = activity.pop("report", {})
        for old, new in (("legacy_status","status"), ("legacy_actual_minutes","actual_minutes"),
                         ("legacy_note","quality")):
            value = activity.pop(old, None)
            if value and value != "pending":
                report.setdefault(new, value)
        activity.update(report)


def compact_context(original):
    ctx = deepcopy(original)
    refs = compact_materials(ctx)
    ctx.pop("coverage", None)
    ctx.get("student_identity", {}).pop("id", None)
    # Annual calculations have already used the full history. Preserve individual
    # notes and skipped-work reasons from the older plans in addition to those totals.
    notes = []
    for plan in ctx.get("plans", [])[2:]:
        for activity in plan.get("activities", []):
            report = activity.get("report", {})
            note = report.get("not_done_reason") or report.get("quality") or activity.get("legacy_note")
            if note:
                notes.append(dict(week=plan.get("week"), day=activity.get("day"),
                                  title=activity.get("title"), note=str(note)[:220]))
    if notes:
        ctx["prior_notes"] = notes[:24]
    if "plans" in ctx:
        ctx["plans"] = ctx["plans"][:2]
    for plan in ctx.get("plans", []):
        compact_plan(plan, refs)
    for row in ctx.get("historical_week_summaries", []):
        row.pop("plan_id", None)
    for group in ("exam_results","legacy_results","external_exam_results"):
        for exam in ctx.get(group, []):
            exam.pop("id", None)
            # Section scores retain subject-level accuracy. Do not send answer keys.
            result = exam.get("result", {})
            questions = result.pop("questions", [])
            if questions and not result.get("sections"):
                scores = {}
                for question in questions:
                    if not isinstance(question, dict):
                        continue
                    subject = question.get("subject") or "unknown"
                    status = question.get("status")
                    if status in ("correct","wrong","unanswered"):
                        counts = scores.setdefault(subject, {})
                        counts[status] = counts.get(status, 0) + 1
                result["question_summary"] = scores
    for msg in ctx.get("human_chat", []):
        msg.pop("id", None)
        for role in ("sender","recipient"):
            if role in msg:
                msg[role] = msg[role].get("role")
    for group in ("human_chat","ai_chat"):
        for msg in ctx.get(group, []):
            msg["date"] = msg["date"][:16]
    for turn in ctx.get("ai_chat", [])[:-4]:
        if len(turn["assistant"]) > 220:
            turn["assistant"] = turn["assistant"][:220]+"…"
    stats = ctx.get("advisor_statistics", {})
    for key in ("due_reviews","repeated_skips"):
        for row in stats.get(key, []):
            row["ref"] = refs.get(row.pop("topic_id", None))
    ctx = clean(ctx)
    for book in ctx.get("available_books", []):
        if "topics" in book:
            book["topics"] = table(book["topics"])
    for plan in ctx.get("plans", []):
        for key in ("dates","activities"):
            if key in plan:
                plan[key] = table(plan[key])
    path = ctx.get("study_path", {})
    if path.get("checkpoints"):
        rows = [dict(month=month, subject=subject, **record)
                for month,subjects in path["checkpoints"].items() for subject,record in subjects.items()]
        path["checkpoints"] = table(rows)
    for section, keys in (
        (ctx, ("prior_notes","historical_week_summaries","human_chat","ai_chat","legacy_results")),
        (ctx.get("academic_calendar", {}), ("nodes","items")),
        (ctx.get("advisor_statistics", {}), ("due_reviews","repeated_skips","scheduled_hours")),
        (ctx.get("advisor_statistics", {}).get("competition", {}), ("days",)),
    ):
        for key in keys:
            if key in section:
                section[key] = table(section[key])
    for subject in ctx.get("advisor_statistics", {}).get("subjects", []):
        if "weeks" in subject:
            subject["weeks"] = table(subject["weeks"])
    for day in ctx.get("guidance", {}).get("week", []):
        published = day.get("published", {})
        if "activities" in published:
            published["activities"] = table(published["activities"])
    for section in (ctx.get("advisor_statistics", {}), ctx.get("guidance", {})):
        year = section.get("year", {})
        for key, label in (("subjects","subject"),("months","month")):
            if key in year:
                year[key] = table([{label:name, **stats} for name,stats in year[key].items()])
    return ctx


def compact_data(data):
    if "student_context" in data:
        return {**data, "student_context":compact_context(data["student_context"])}
    if "student_profile" in data:
        return compact_context(data)
    if "previous_conversation" in data:
        turns = data["previous_conversation"][-3:]
        return {**data, "previous_conversation":[dict(student=t["student"][:300],assistant=t["assistant"][:300]) for t in turns]}
    return data


def wire_schema(schema):
    # Remove schema annotations only, never properties named "title" or validation rules.
    def strip(value):
        if isinstance(value,list):
            return [strip(v) for v in value]
        if not isinstance(value,dict):
            return value
        return {k:({name:strip(v) for name,v in item.items()} if k in ("properties","$defs") else strip(item))
                for k,item in value.items() if k != "title"}
    return strip(getattr(schema, "provider_schema", schema.model_json_schema)())


def messages(base, prompt, data, schema):
    system = base+"\n"+prompt
    if "student_context" in data or "student_profile" in data:
        system += ("\nTables: rows follow columns in order; shared values apply to every row. "
                   "Null/omitted evidence is unknown. Use only relevant evidence; avoid repeating facts.")
    system += "\nJSON schema: "+encode(wire_schema(schema))
    return [{"role":"system","content":system},{"role":"user","content":encode(compact_data(data))}]
