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
question = record(topic=string, assessment=string, strengths=string, gaps=string, corrections=string)
FORMAT = {
    "type": "json_schema", "name": "interview_feedback", "strict": True,
    "schema": record(first=question, second=question,
                     review={"type": "array", "items": record(topic=string, focus=string)},
                     recommendation=string),
}

SAMPLE = {
    "first": {
        "topic": "AI hallucinations",
        "assessment": "Check whether your definition explains why an answer can sound convincing.",
        "strengths": "A strong definition mentions a plausible but unsupported claim.",
        "gaps": "Explain why predicting likely text does not guarantee factual accuracy.",
        "corrections": "An omission alone does not establish that a model invented information.",
    },
    "second": {
        "topic": "Checking reported revenue",
        "assessment": "Compare your process with the steps below.",
        "strengths": "A strong answer checks the figure against the original statements.",
        "gaps": "Include the reporting period, currency and units.",
        "corrections": "A failed text search alone cannot prove that the figure is false.",
    },
    "review": [
        {"topic": "Hallucinations", "focus": "Distinguish an unsupported claim from a missing detail."},
        {"topic": "Verification", "focus": "Trace a number to the financial statements and notes."},
    ],
    "recommendation": "Define the problem, give a revenue example and explain when you would flag it for review.",
}


def sections(data):
    questions = [data["first"], data["second"]]
    yield HEADINGS[0], ["Question", "Topic", "Assessment"], [
        [str(i), q["topic"], q["assessment"]] for i, q in enumerate(questions, 1)]
    for heading, key in zip(HEADINGS[1:4], ("strengths", "gaps", "corrections")):
        yield heading, [], [[f"Question {i}", q[key]] for i, q in enumerate(questions, 1)]
    yield HEADINGS[4], ["Topic", "Focus"], [[r["topic"], r["focus"]] for r in data["review"]]
    yield HEADINGS[5], [], [["", data["recommendation"]]]


def render(data):
    html, text = [], []
    for title, columns, rows in sections(data):
        html.append(f"<h3>{title}</h3>")
        text.append(title)
        if columns:
            html.append("<table><thead><tr>" + "".join(f"<th>{c}</th>" for c in columns)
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
