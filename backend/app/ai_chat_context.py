"""Select educational evidence locally, before serializing a student chat request."""
import json

from app.ai_preparation import normalize


def pick(row, *keys):
    return {k:row[k] for k in keys if k in row}


def norm(value):
    return normalize(value or "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")).lower()


def mentions(text, phrase):
    return bool(phrase) and f" {phrase} " in f" {norm(text)} "


def follow_up(message):
    text = norm(message)
    return text in {"چرا","چطور","بله","نه","آره","خب","بعد","مثلا","ادامه بده","نفهمیدم","متوجه نشدم"} or text.isdigit() or any(mentions(text,word) for word in (
        "قبلی", "همون", "همان", "ادامه", "دوباره", "بیشتر توضیح", "منظورت", "اینم", "حالا",
        "مثال بزن", "برام باز", "روش دیگه", "ساده تر", "اون", "اینو", "بعدش", "بیشتر بگو", "یعنی چی", "همین", "اشتباه کردم", "جوابم"))


def classification_data(context, message):
    data = {"latest_message":message}
    if follow_up(message):
        # Only send enough to disambiguate short replies, never the student profile.
        data["previous_conversation"] = [
            {"student":t["student"][:160], "assistant":t["assistant"][:140]}
            for t in context.get("ai_chat", [])[-2:]]
    return data


def matches_subject(value, subjects):
    name = norm(value)
    return any(mentions(name,s) or mentions(s,name) for s in subjects)


def subject_names(context, topic, message):
    guidance = context.get("guidance", {})
    known = set(guidance.get("year", {}).get("subjects", {}))
    known.update(b.get("subject") for b in context.get("available_books", []))
    known.update((context.get("academic_calendar") or {}).get("pace", {}))
    names = {norm(s) for s in known if s and mentions(message,norm(s))}
    names.update(norm(s) for s in topic.subjects[:5] if norm(s))
    if not names and (topic.followup or follow_up(message)):
        for t in reversed(context.get("ai_chat", [])[-3:]):
            names.update(norm(s) for s in known if s and mentions(t["student"],norm(s)))
            if names:
                break
    if not names and topic.kind == "exam":
        exams = guidance.get("exams", [])
        if exams:
            nearest = exams[0]["exam_date"]
            names.update(norm(e["subject"].removeprefix("امتحان ")) for e in exams if e["exam_date"]==nearest)
    return names


def materials(context, subjects, terms, broad):
    """Prioritize exact topic/chapter matches, then weak or currently due work."""
    calendar = context.get("academic_calendar") or {}
    included = [b for b in context.get("available_books", []) if broad or matches_subject(b.get("subject"), subjects)]
    def score(row):
        text = norm(" ".join(row.get(k) or "" for k in ("chapter","title","subtitle","topics")))
        return (sum(mentions(text,t) for t in terms),
                row.get("year",{}).get("signal")=="needs_practice",
                row.get("in_scope", False), not row.get("year",{}).get("done"))

    books = []
    for book in included:
        entry = pick(book,"title","grade","subject","publication_year")
        entry["topics"] = []
        if not broad:
            best = sorted(book.get("topics", []),key=score,reverse=True)[:6]
            entry["topics"] = [pick(t,"chapter","title","subtitle","question_type","question_count",
                                    "assigned_questions","reported_questions","available","year") for t in best]
        books.append(entry)
    result = {"available_books":books}
    syllabus = {"pace":{s:r for s,r in calendar.get("pace",{}).items() if broad or matches_subject(s,subjects)}}
    for key in ("nodes","items"):
        rows = [r for r in calendar.get(key,[]) if broad or matches_subject(r.get("subject"),subjects)]
        if broad:
            rows = [r for r in rows if r.get("in_scope")]
        syllabus[key] = [pick(r,"title","topics","subject","target_date","hard_deadline","progress","year")
                         for r in sorted(rows,key=score,reverse=True)[:12]]
    result["academic_calendar"] = syllabus
    return result


def relevant_history(ctx, subjects, terms, kind, continuing):
    words = set(terms) | subjects
    if kind == "wellbeing":
        words.update(("استرس","خسته","اضطراب","تمرکز","خواب","انگیزه","انرژی","نگران","حوصله"))
    def related(text):
        return any(mentions(text,w) for w in (subjects if subjects and kind != "wellbeing" else words))
    ai = ctx.get("ai_chat", [])
    turns = [t for t in ai if related(t["student"])]
    if continuing:
        turns = ai[-2:]
    elif kind == "concept":
        turns = []
    result = {"ai_chat":turns[-2:] if continuing else [
        {**t, "assistant":t["assistant"][:180]} for t in turns[-2:]]}
    if kind != "concept":
        human = [m for m in ctx.get("human_chat",[]) if related(m["text"]) or
                 (not subjects and kind in ("plan","progress"))]
        result["human_chat"] = human[-4:]
    return result


def filtered_day(day, subjects):
    result = pick(day, "date","day","busy","capacity")
    result["required"] = [t for t in day.get("required",[]) if not subjects or matches_subject(t["subject"],subjects)]
    published = day.get("published")
    if published:
        result["published"] = {"mode":published["mode"],"activities":[
            a for a in published["activities"] if not subjects or matches_subject(a.get("subject"),subjects)
            or any(mentions(a["title"],s) for s in subjects)]}
    return result


def recent_work(context, subjects, wellbeing):
    records = []
    for plan in context.get("plans",[])[:2]:
        if wellbeing:
            for day, report in plan.get("daily_reports",{}).items():
                records.append({**report, "week":plan["week"],"day":day})
        else:
            for a in reversed(plan.get("activities",[])):
                if a.get("report") and (not subjects or matches_subject(a.get("subject"),subjects)
                                        or any(mentions(a["title"],s) for s in subjects)):
                    records.append(dict(week=plan["week"], **pick(a,"day","title","planned_minutes","report")))
    return records[:6]


def select_context(context, topic, message):
    """Build a fresh allowlist; never forward raw histories or advisor-only fields."""
    kind = topic.kind if topic.kind in {"concept","subject","plan","progress","exam","wellbeing"} else "plan"
    subjects = subject_names(context, topic, message)
    continuing = topic.followup or follow_up(message)
    terms = {norm(t) for t in topic.terms[:6] if norm(t)}
    for field in context.get("available_books",[]):
        if matches_subject(field.get("subject"),subjects):
            for row in field.get("topics",[]):
                for key in ("chapter","title","subtitle"):
                    phrase = norm(row.get(key))
                    if phrase and mentions(message,phrase):
                        terms.add(phrase)
    guidance = context.get("guidance", {})
    year = guidance.get("year", {})
    profile = context.get("student_profile", {})
    matched = {s:v for s,v in year.get("subjects",{}).items() if matches_subject(s,subjects)}
    result = {"student_profile":pick(profile,"grade","major","education_level")}
    result.update(relevant_history(context,subjects,terms,kind,continuing))
    if kind == "concept":
        result["level"] = {s:pick(v,"signal","study_days","correct_pct","scored") for s,v in matched.items()}
        return result

    result["student_profile"].update(pick(profile,"goal"))
    broad = not subjects
    for key in ("strengths","weaknesses"):
        values = profile.get(key, [])
        if isinstance(values, str):
            try:
                values = json.loads(values)
            except ValueError:
                values = [values]
        if isinstance(values, list):
            result["student_profile"][key] = [
                v for v in values if isinstance(v, str) and (broad or matches_subject(v, subjects))]
    week = guidance.get("week", [])
    exams = guidance.get("exams", [])
    g = result["guidance"] = pick(guidance,"tehran_time")
    if kind == "wellbeing":
        g["week"] = week[:2]
        g["exams"] = [pick(e,"subject","exam_date") for e in exams[:3]]
        result["recent_daily_reports"] = recent_work(context, subjects, True)
        if matched:
            g["year"] = {"subjects":matched}
        return result

    g["exams"] = [e for e in exams if broad or matches_subject(e["subject"],subjects)][:10]
    g["priorities"] = [p for p in guidance.get("priorities",[]) if broad or matches_subject(p["subject"],subjects)]
    g["year"] = pick(year,"start","days_until_end_of_khordad")
    g["year"]["subjects"] = year.get("subjects",{}) if broad else matched
    exam_results = year.get("exam_results",{})
    g["year"]["exam_results"] = exam_results if broad else {
        "subjects":{s:v for s,v in exam_results.get("subjects",{}).items() if matches_subject(s,subjects)}}
    if broad:
        g["year"].update(pick(year,"months","totals"))
    if kind in ("subject","progress","exam"):
        result["recent_work"] = recent_work(context,subjects,False)
        scores = []
        for e in context.get("exam_results",[]):
            for r in e.get("result",{}).get("sections",[]):
                if broad or matches_subject(r.get("title"),subjects):
                    scores.append(dict(date=e.get("date"),section=r))
        for e in context.get("external_exam_results",[]):
            for r in e.get("subjects",[]):
                if broad or matches_subject(r.get("name"),subjects):
                    scores.append(dict(date=e.get("exam_date"),section=r))
        result["recent_results"] = scores[:10]
    if kind == "plan":
        g["week"] = week
        if any(mentions(message,w) for w in ("امروز","الان","امشب")) and not any(
                mentions(message,w) for w in ("هفته","روزهای","سال","ماه")):
            g["week"] = week[:2]
    elif kind != "progress":
        g["week"] = [filtered_day(d,subjects) for d in week]
    result.update(materials(context, subjects, terms, broad))
    return result
