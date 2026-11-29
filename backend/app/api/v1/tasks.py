"""Admin endpoints for the two Windows scheduled tasks (backup / disk check).

The tasks themselves live in Windows Task Scheduler; this router only exposes a
status read and an on/off switch so the blog admin UI can control them without
touching a terminal.  On non-Windows hosts (or if the Task Scheduler service is
unavailable) the endpoints report ``supported: false`` instead of failing.
"""

from __future__ import annotations

import asyncio
import json
import logging
import platform
import subprocess
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, status

from app.core.config import BACKEND_DIR
from app.core.deps import CurrentUser
from app.schemas import ScheduledTasksOut

logger = logging.getLogger("app")

router = APIRouter(prefix="/admin/tasks", tags=["tasks"])

# backend/app/api/v1/tasks.py -> project root (two levels above backend/)
SCRIPTS_DIR = BACKEND_DIR.parent / "scripts"
MANAGE_SCRIPT = SCRIPTS_DIR / "manage-tasks.ps1"

VALID_TASKS = ("backup", "disk-check")

TaskKey = Literal["backup", "disk-check"]


def _run_powershell(args: list[str]) -> list[dict[str, Any]]:
    """Run the management script synchronously and parse its JSON output."""
    cmd = [
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(MANAGE_SCRIPT),
        *args,
    ]
    completed = subprocess.run(  # noqa: S603 - fixed, trusted command; args validated
        cmd,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip() or "未知错误"
        logger.warning("manage-tasks.ps1 failed (%s): %s", completed.returncode, detail)
        raise RuntimeError(detail[:300])
    output = completed.stdout.strip()
    if not output:
        return []
    data = json.loads(output)
    return data if isinstance(data, list) else [data]


async def _invoke(args: list[str]) -> list[dict[str, Any]]:
    """Run the blocking PowerShell call off the event loop."""
    return await asyncio.to_thread(_run_powershell, args)


def _unsupported() -> ScheduledTasksOut:
    return ScheduledTasksOut(
        supported=False,
        tasks=[
            {"task": key, "name": name, "enabled": False, "state": "unsupported"}
            for key, name in (("backup", "PurinBlog-Backup"), ("disk-check", "PurinBlog-DiskCheck"))
        ],
    )


@router.get("", response_model=ScheduledTasksOut, summary="查询计划任务开关状态")
async def list_tasks(user: CurrentUser) -> ScheduledTasksOut:
    del user  # admin-only endpoint; identity not otherwise needed
    if platform.system() != "Windows" or not MANAGE_SCRIPT.exists():
        return _unsupported()
    try:
        items = await _invoke(["-Action", "status"])
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        logger.warning("无法读取计划任务状态: %s", exc)
        return ScheduledTasksOut(supported=False, tasks=[])
    return ScheduledTasksOut(supported=True, tasks=items)


@router.put("/{task}", response_model=ScheduledTasksOut, summary="切换计划任务开关")
async def toggle_task(task: TaskKey, enabled: bool, user: CurrentUser) -> ScheduledTasksOut:
    del user
    if task not in VALID_TASKS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="未知的计划任务")
    if platform.system() != "Windows" or not MANAGE_SCRIPT.exists():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="当前系统不支持 Windows 计划任务")
    action = "enable" if enabled else "disable"
    try:
        items = await _invoke(["-Action", action, "-Task", task])
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        logger.warning("切换计划任务 %s 失败: %s", task, exc)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    return ScheduledTasksOut(supported=True, tasks=items)
