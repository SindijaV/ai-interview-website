"""Read the course notes and rotate topics without storing candidate answers."""
from pathlib import Path
import json
import random
import re

ROOT = Path(__file__).resolve().parent


def load_topics():
    sections = []
    for source in ("anthropic", "ibm_technology", "karpathy"):
        notes = (ROOT / "knowledge" / (source + ".md")).read_text(encoding="utf-8")
        for section in notes.split("\n## ")[1:]:
            title, body = section.split("\n", 1)
            if title.startswith("Recommended additional"):
                continue
            title = re.sub(r"^\[\d+\. (.*?)\]\(.*\)$", r"\1", title)
            sections.append((source, title, body.strip()))
    lines = (ROOT / "questions.txt").read_text(encoding="utf-8").splitlines()
    if len(sections) != len(lines):
        raise ValueError("Check that each course section has a question pair.")
    keys = (ROOT / "answers.txt").read_text(encoding="utf-8").splitlines()
    if len(keys) != 2 * len(lines):
        raise ValueError("Each question needs its own answer key.")
    topics = []
    for (source, title, notes), line in zip(sections, lines):
        index, basic, applied = line.split("|")
        paragraphs = [p for p in notes.splitlines() if p.startswith("- ")]
        point = paragraphs[int(index)-1][2:].replace("**", "")
        start = 2 * len(topics)
        criteria = [key.split("|") for key in keys[start:start+2]]
        topics.append(dict(criteria=criteria, source=source, title=title, notes=notes, point=point,
                           basic=basic, applied=applied))
    return topics


def draw(topics, state):
    # Alternate the two question styles for every topic on successive cycles.
    if not state.get("deck"):
        if "order" not in state:
            state["order"] = random.sample(range(len(topics)), len(topics))
        else:
            state["order"] = state["order"][1:] + state["order"][:1]
        left, right = state["order"][::2], state["order"][1::2]
        recent = state.get("recent", [])
        for group in (left, right):
            random.shuffle(group)
            group.sort(key=lambda i: i in recent)
        state["deck"] = [i for pair in zip(left, right) for i in pair]
    index = state["deck"].pop(0)
    state["recent"] = (state.get("recent", []) + [index])[-6:]
    return topics[index]


if __name__ == "__main__":
    path = ROOT / ".interview-progress.json"
    state = json.loads(path.read_text()) if path.exists() else {}
    topic = draw(load_topics(), state)
    path.write_text(json.dumps(state))
    print(json.dumps({k: v for k, v in topic.items() if k != "notes"}, ensure_ascii=False))
