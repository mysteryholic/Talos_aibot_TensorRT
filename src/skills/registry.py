from __future__ import annotations

import logging
from typing import Optional

_log = logging.getLogger(__name__)

ALLOWED_SKILLS: dict[str, str] = {
    "wave": "손을 흔들어 인사/환영합니다",
    "pointing_left": "왼쪽 방향을 가리킵니다",
    "pointing_right": "오른쪽 방향을 가리킵니다",
    "pointing_front": "앞쪽 방향을 가리킵니다",
    "idle": "동작 없이 대기합니다",
}

SKILL_ID_MAP: dict[str, int] = {
    "idle": 0,
    "wave": 1,
    "pointing_left": 2,
    "pointing_right": 3,
    "pointing_front": 4,
}

SRV_TYPE = "example_interfaces/srv/AddTwoInts"
SERVICE_NAME = "/play_motion"

_motion_client: Optional[object] = None


def _get_client():
    global _motion_client
    if _motion_client is not None:
        return _motion_client
    try:
        from zenoh_ros2_sdk import ROS2ServiceClient
        _motion_client = ROS2ServiceClient(
            service_name=SERVICE_NAME, srv_type=SRV_TYPE,
        )
        _log.info("Connected to %s (zenoh)", SERVICE_NAME)
    except Exception as e:
        _log.warning("Cannot create Zenoh client for %s: %s", SERVICE_NAME, e)
    return _motion_client


def validate_actions(actions: list) -> list[dict]:
    """Keep only actions whose skill name is in the allowed set."""
    valid = []
    for action in actions:
        if isinstance(action, str):
            action = {"skill": action}
        if not isinstance(action, dict):
            continue
        skill = action.get("skill", "")
        if skill in ALLOWED_SKILLS:
            valid.append(action)
    return valid


def execute_skills(actions: list[dict]) -> list[str]:
    """Execute skills via the /play_motion Zenoh service."""
    logs: list[str] = []
    client = _get_client()

    for action in actions:
        skill = action.get("skill", "idle")
        skill_id = SKILL_ID_MAP.get(skill)

        if skill == "idle" or skill_id is None:
            logs.append(f"  [SKIP] {skill}()")
            continue

        if client is None:
            logs.append(f"  [EXEC] {skill}() — no zenoh client, skipped")
            continue

        try:
            resp = client.call(a=skill_id, b=0)
            
            if resp is None:
                logs.append(f"  [EXEC] {skill}() -> TIMEOUT/ERROR (no response)")
                continue

            ok = resp.sum == 1
            tag = "OK" if ok else f"FAIL(code={resp.sum})"
            logs.append(f"  [EXEC] {skill}() -> {tag}")
        except Exception as e:
            print(f"[DEBUG-NETWORK] ❌ 오류 발생: {e}")
            logs.append(f"  [EXEC] {skill}() -> ERROR: {e}")

    return logs
