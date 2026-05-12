from __future__ import annotations

import re
from typing import Any

from app.playbooks.loader import load_playbook


_SECTION_HEADING = re.compile(r"^##\s+(?P<title>.+?)\s*$")


def build_playbook_context(
    active_playbooks: list[str] | None = None,
    *,
    manager_id: str | None = None,
) -> list[dict[str, Any]]:
    playbook_ids = _normalize_playbook_ids(active_playbooks)
    contexts: list[dict[str, Any]] = []
    for playbook_id in playbook_ids:
        content = load_playbook(playbook_id, manager_id=manager_id)
        if not content:
            continue
        sections = _parse_sections(content)
        contexts.append(
            {
                "id": playbook_id,
                "name": playbook_id,
                "summary": _build_summary(playbook_id, sections),
                "sections": sections,
                "prompt_context": _build_prompt_context(playbook_id, sections),
            }
        )
    return contexts


def summarize_playbook_context(request: Any) -> str:
    contexts = _extract_contexts(request)
    if not contexts:
        return ""
    parts = []
    for context in contexts:
        section_titles = [section["title"] for section in context["sections"][:3]]
        if section_titles:
            parts.append(f"{context['id']}: {', '.join(section_titles)}")
        else:
            parts.append(str(context["id"]))
    return " | ".join(parts)


def format_playbook_context_detail(request: Any) -> str:
    contexts = _extract_contexts(request)
    if not contexts:
        return "플레이북 컨텍스트가 전달되지 않았습니다."

    details: list[str] = []
    for context in contexts:
        details.append(f"[playbook:{context['id']}]")
        for section in context["sections"]:
            details.append(f"## {section['title']}")
            for line in section["items"]:
                details.append(f"- {line}")
    return "\n".join(details)


def _extract_contexts(request: Any) -> list[dict[str, Any]]:
    active_playbooks = getattr(request, "active_playbooks", None)
    manager_id = getattr(request, "manager_id", None)
    contexts = build_playbook_context(active_playbooks, manager_id=manager_id)
    if contexts:
        return contexts

    business_type = getattr(request, "business_type", None)
    if business_type:
        return build_playbook_context([business_type], manager_id=manager_id)
    return []


def _normalize_playbook_ids(active_playbooks: list[str] | None) -> list[str]:
    if not active_playbooks:
        return []
    normalized: list[str] = []
    for playbook_id in active_playbooks:
        candidate = str(playbook_id).strip()
        if candidate and candidate not in normalized:
            normalized.append(candidate)
    return normalized


def _parse_sections(content: str) -> list[dict[str, Any]]:
    sections: list[dict[str, Any]] = []
    current_title: str | None = None
    current_items: list[str] = []

    def flush() -> None:
        nonlocal current_title, current_items
        if current_title is None:
            return
        sections.append(
            {
                "title": current_title,
                "items": current_items[:],
            }
        )
        current_items = []

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = _SECTION_HEADING.match(line)
        if match:
            flush()
            current_title = match.group("title").strip()
            continue
        if current_title is None:
            continue
        if line.startswith("- "):
            current_items.append(line[2:].strip())
        else:
            current_items.append(line)

    flush()
    return sections


def _build_summary(playbook_id: str, sections: list[dict[str, Any]]) -> str:
    section_titles = [section["title"] for section in sections[:4]]
    if not section_titles:
        return f"{playbook_id} 플레이북"
    return f"{playbook_id} 플레이북: {', '.join(section_titles)}"


def _build_prompt_context(playbook_id: str, sections: list[dict[str, Any]]) -> str:
    lines = [f"[playbook:{playbook_id}]"]
    for section in sections:
        lines.append(f"## {section['title']}")
        for item in section["items"][:4]:
            lines.append(f"- {item}")
    return "\n".join(lines)
