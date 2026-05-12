import json
from functools import lru_cache
from pathlib import Path
from typing import Any


PEOPLE_LABOR_SUBAGENT_DIR = (
    Path(__file__).resolve().parents[2] / "agents" / "subagents" / "people_labor"
)
PLAYBOOK_DIR = PEOPLE_LABOR_SUBAGENT_DIR / "playbooks"
DEFAULT_STARTUP_TYPE = "local_service"


@lru_cache
def load_startup_playbooks() -> dict[str, dict[str, Any]]:
    playbooks: dict[str, dict[str, Any]] = {}
    for path in sorted(PLAYBOOK_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        startup_type = str(data["startup_type"])
        playbooks[startup_type] = data
    return playbooks


def select_startup_playbook(context: dict[str, Any]) -> dict[str, Any]:
    playbooks = load_startup_playbooks()
    explicit_type = normalize_token(context.get("startup_type"))
    if explicit_type in playbooks:
        return playbooks[explicit_type]

    explicit_label = str(context.get("startup_type_label") or "")
    if explicit_label:
        for playbook in playbooks.values():
            if explicit_label == playbook.get("label"):
                return playbook

    classified_type = classify_startup_type(context, playbooks)
    return playbooks[classified_type]


def classify_startup_type(
    context: dict[str, Any],
    playbooks: dict[str, dict[str, Any]] | None = None,
) -> str:
    playbooks = playbooks or load_startup_playbooks()
    business_text = build_classification_text(context)
    best_startup_type = DEFAULT_STARTUP_TYPE
    best_score = 0

    for startup_type, playbook in playbooks.items():
        keywords = [str(keyword).lower() for keyword in playbook.get("keywords", [])]
        examples = [
            str(example).lower() for example in playbook.get("item_examples", [])
        ]
        business_forms = [
            str(form).lower() for form in playbook.get("business_forms", [])
        ]
        score = sum(2 for keyword in keywords if keyword in business_text)
        score += sum(2 for example in examples if example in business_text)
        score += sum(1 for form in business_forms if form in business_text)

        if score > best_score:
            best_startup_type = startup_type
            best_score = score

    return best_startup_type if best_score > 0 else DEFAULT_STARTUP_TYPE


def build_classification_text(context: dict[str, Any]) -> str:
    values = []
    for key in (
        "business_type",
        "business_form",
        "item",
        "role",
        "operation_type",
        "work_mode",
        "production_type",
        "sales_channel",
        "original_message",
    ):
        value = context.get(key)
        if isinstance(value, list):
            values.extend(str(item) for item in value)
        elif value:
            values.append(str(value))
    return " ".join(values).lower()


def normalize_token(value: object) -> str:
    return str(value or "").strip().lower().replace("-", "_")

