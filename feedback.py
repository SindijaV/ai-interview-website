"""One feedback layout for the website and its plain-text download."""
from html import escape

HEADINGS = (
    "1. Performance overview", "2. Strengths", "3. Knowledge gaps",
    "4. Incorrect answers", "5. What to review", "Final recommendation for your oral exam",
)


def record(**fields):
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}


string = {"type": "string"}
question = record(relevant={"type":"boolean"}, point_one=string, point_two=string,
                  errors={"type":"array", "items":record(claim=string, correction=string)})
FORMAT = {
    "type": "json_schema", "name": "interview_feedback", "strict": True,
    "schema": record(first=question, second=question),
}

RULE = "Each supported point earns 1 mark. A factual error caps the score at 1/2. Skipped and off-topic answers earn 0. Unscored means manual review."

def sections(data):
    questions = [data["first"], data["second"]]
    yield HEADINGS[0], ["Question", "Topic", "Assessment"], [
        [str(i), q["topic"], q["assessment"]] for i, q in enumerate(questions, 1)]
    if "model" in questions[0]:
        yield "Scoring guide", [], [["", RULE]]
    for heading, key in zip(HEADINGS[1:4], ("strengths", "gaps", "corrections")):
        entries = []
        for i, q in enumerate(questions, 1):
            entries.append([f"Question {i}", q[key]])
            if key == "corrections" and "model" in q:
                entries.append([f"Model answer {i}", q["model"]])
        yield heading, [], entries
    yield HEADINGS[4], ["Topic", "Focus"], [[r["topic"], r["focus"]] for r in data["review"]]
    yield HEADINGS[5], [], [["", data["recommendation"]]]


def render(data):
    html, text = [], []
    for title, columns, rows in sections(data):
        if title == "Scoring guide":
            html.append(f"<p class='rubric'>{escape(RULE)}</p>")
            text.append(RULE)
            continue
        html.append(f"<h3>{title}</h3>")
        text.append(title)
        if columns:
            html.append(f'<table class="cols{len(columns)}"><thead><tr>' + "".join(f"<th>{c}</th>" for c in columns)
                        + "</tr></thead><tbody>")
            text.append(" | ".join(columns))
            for row in rows:
                html.append("<tr>" + "".join(f"<td>{escape(v)}</td>" for v in row) + "</tr>")
                text.append(" | ".join(row))
            html.append("</tbody></table>")
        else:
            for label, body in rows:
                prefix = f"<strong>{label}</strong> · " if label else ""
                html.append(f"<p>{prefix}{escape(body)}</p>")
                text.append(" — ".join(filter(None, [label, body])))
        text.append("")
    return '<div class="evaluation">' + "".join(html) + '</div>', "\n".join(text)


def previous_feedback(text):
    """Regroup a completed session in the earlier Answer Evaluation format locally."""
    if not text.startswith("Answer Evaluation:") or "Study Recommendations:" not in text:
        return None
    answers, study = text.split("Study Recommendations:", 1)
    groups = answers.split("Candidate’s ")[1:]
    if len(groups) != 2 or "Overall," not in study:
        return None
    result = {}
    for key, block in zip(("first", "second"), groups):
        if " about " not in block or "Strengths:" not in block or "Gaps and Corrections:" not in block:
            return None
        topic = block.splitlines()[0].split(" about ", 1)[-1].rstrip(":")
        positive, negative = block.split("Strengths:", 1)[1].split("Gaps and Corrections:", 1)
        good = [s[2:] for s in positive.splitlines() if s.startswith("- ")]
        points = [s[2:] for s in negative.splitlines() if s.startswith("- ")]
        if not good or not points:
            return None
        gaps = [p for p in points if p.startswith(("The definition", "Could expand", "The answer could"))]
        corrections = [p for p in points if p not in gaps and not p.startswith("Recommendation:")]
        result[key] = dict(topic=topic, assessment=(gaps or good)[0], strengths=" ".join(good),
                           gaps=" ".join(gaps) or "No separate gap identified.",
                           corrections=" ".join(corrections) or "No separate correction identified.")
    review, overall = study.split("Overall,", 1)
    result["review"] = [{"topic": f"Review {i}", "focus": s[2:]} for i, s in
                        enumerate((s for s in review.splitlines() if s.startswith("- ")), 1)]
    tips = [s[2:] for s in answers.splitlines() if s.startswith("- Recommendation:")]
    result["recommendation"] = " ".join(["Overall," + overall] + tips)
    return result
