from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
PLAYBOOK_DIR = REPO_ROOT / "playbooks"
SUBAGENT_PLAYBOOKS_DIR = REPO_ROOT / "backend" / "app" / "agents" / "subagents"


def list_playbooks(manager_id: str | None = None) -> list[dict[str, str]]:
    paths = _playbook_paths(manager_id)
    unique_paths: list[Path] = []
    seen_stems: set[str] = set()
    for path in paths:
        if path.stem in seen_stems:
            continue
        seen_stems.add(path.stem)
        unique_paths.append(path)
    return [
        {"id": path.stem, "name": path.stem}
        for path in unique_paths
    ]


def load_playbook(playbook_id: str, manager_id: str | None = None) -> str | None:
    for path in _playbook_paths(manager_id, playbook_id):
        if path.exists():
            return path.read_text(encoding="utf-8")
    return None


def _playbook_paths(
    manager_id: str | None = None, playbook_id: str | None = None
) -> list[Path]:
    if playbook_id is None:
        global_paths = sorted(PLAYBOOK_DIR.glob("*.md"))
        if manager_id:
            manager_dir = _manager_playbook_dir(manager_id)
            if manager_dir.exists():
                manager_paths = sorted(manager_dir.glob("*.md"))
                manager_stems = {path.stem for path in manager_paths}
                return manager_paths + [
                    path for path in global_paths if path.stem not in manager_stems
                ]
        return global_paths

    candidates: list[Path] = []
    if manager_id:
        candidates.append(_manager_playbook_dir(manager_id) / f"{playbook_id}.md")
    candidates.append(PLAYBOOK_DIR / f"{playbook_id}.md")
    return candidates


def _manager_playbook_dir(manager_id: str) -> Path:
    return SUBAGENT_PLAYBOOKS_DIR / manager_id / "playbooks"
