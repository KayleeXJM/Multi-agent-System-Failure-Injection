"""Locate a run's scenario folder on this machine (stdlib only, safe to import anywhere).

Pipeline JSONs store config.scenario_dir as an absolute path on the machine that ran them, e.g.
/home/<user>/.cache/huggingface/hub/datasets--ServiceNow--PiSAs/snapshots/<rev>/meeting_allocation/scenario_08.
If that path does not exist here and lies in a Hugging Face cache, the same snapshot is looked up in
this machine's cache ($HF_HUB_CACHE, else $HF_HOME/hub, else ~/.cache/huggingface/hub).
"""

from __future__ import annotations

import os
from pathlib import Path

_HUB_MARK = "/huggingface/hub/"


def _local_hub() -> Path:
    if os.environ.get("HF_HUB_CACHE"):
        return Path(os.environ["HF_HUB_CACHE"])
    if os.environ.get("HF_HOME"):
        return Path(os.environ["HF_HOME"]) / "hub"
    return Path.home() / ".cache" / "huggingface" / "hub"


def scenario_dir(recorded: str | os.PathLike) -> Path:
    path = Path(recorded)
    if path.exists():
        return path
    s = path.as_posix()
    if _HUB_MARK in s:
        local = _local_hub() / s.split(_HUB_MARK, 1)[1]
        if local.exists():
            return local
    raise FileNotFoundError(f"scenario folder {path} not found (and no copy in the local HF cache {_local_hub()})")
