from pathlib import Path


PLAYBOOK_DIR = Path(__file__).resolve().parent


def load_market_validation_playbook(playbook_id: str) -> str | None:
    safe_id = _safe_playbook_id(playbook_id)
    if not safe_id:
        return None
    path = PLAYBOOK_DIR / f"{safe_id}.md"
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def parse_sections(content: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current_section = ""
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            current_section = line[3:].strip()
            sections.setdefault(current_section, [])
            continue
        if not current_section:
            continue
        if line.startswith("- "):
            sections[current_section].append(line[2:].strip())
    return sections


def get_market_validation_rules(
    playbook_ids: list[str],
    section: str,
) -> list[str]:
    rules: list[str] = []
    seen: set[str] = set()
    for playbook_id in playbook_ids:
        content = load_market_validation_playbook(playbook_id)
        if content is None:
            continue
        for rule in parse_sections(content).get(section, []):
            if rule in seen:
                continue
            seen.add(rule)
            rules.append(rule)
    return rules


def _safe_playbook_id(playbook_id: str) -> str:
    return "".join(
        char for char in str(playbook_id).strip() if char.isalnum() or char in {"_", "-"}
    )

