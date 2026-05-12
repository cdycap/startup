import json
import os
from pathlib import Path

from app.schemas.orchestration import OrchestrationRunRequest, OrchestrationRunResponse


def archive_run(
    request: OrchestrationRunRequest,
    response: OrchestrationRunResponse,
) -> Path | None:
    archive_dir = Path(
        os.getenv("ORCHESTRATION_ARCHIVE_PATH", "storage/orchestration-runs")
    )
    try:
        archive_dir.mkdir(parents=True, exist_ok=True)
        archive_path = archive_dir / f"{response.run_id}.json"
        payload = {
            "request": request.model_dump(mode="json"),
            "response": response.model_dump(mode="json"),
        }
        archive_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError:
        return None
    return archive_path
