"""Execute a previously authorized move without replacing existing files."""
from __future__ import annotations

import os
from pathlib import Path

from audio_rescue.filesystem import hash_file,redirected
from audio_rescue.models import MovePlan
from audio_rescue.planner import preflight_move_plan


def execute_move_plan(plan:MovePlan,review_root:Path)->Path:
    """Move within one volume, preserving data on an uncertain outcome.

    Windows uses a rename that refuses an occupied destination; POSIX uses
    exclusive hard-link creation before unlinking the old name. Cross-volume
    copying and overwrite fallbacks are deliberately prohibited. Run against
    an idle collection; this is not a lock against other filesystem writers.
    """
    if not plan.authorized:
        raise PermissionError("Move plan is not authorized.")
    problems=preflight_move_plan(plan,review_root)
    if problems:
        raise RuntimeError("Execution blocked by preflight: "+", ".join(problems))
    source,destination=Path(plan.source),Path(plan.destination)
    review=Path(review_root)
    if (not source.is_file() or redirected(source) or redirected(review)
            or redirected(destination.parent)
            or source.parent.resolve()!=review.resolve()
            or destination.parent.resolve().parent!=review.resolve().parent):
        raise RuntimeError("Move blocked: unsafe source or destination folder")
    if source.stat().st_dev!=destination.parent.stat().st_dev:
        raise RuntimeError("Move blocked: cross-volume copy is not supported")
    expected_hash,expected_size,_=hash_file(source)
    if any(p.name.casefold()==destination.name.casefold() for p in destination.parent.iterdir()):
        raise FileExistsError(f"Destination already occupied: {destination}")
    if os.name=="nt":
        os.rename(source,destination)
    else:
        os.link(source,destination)
        if not os.path.samefile(source,destination):
            raise RuntimeError("Exclusive link could not be verified; preserve both paths")
        observed_hash,observed_size,_=hash_file(destination)
        if (observed_hash,observed_size)!=(expected_hash,expected_size):
            raise RuntimeError("Linked content changed; preserve both paths")
        source.unlink()
    if source.exists() or not destination.is_file():
        raise RuntimeError("Move outcome uncertain; inspect paths before retrying")
    observed_hash,observed_size,_=hash_file(destination)
    if (observed_hash,observed_size)!=(expected_hash,expected_size):
        raise RuntimeError("Destination content changed; preserve it and inspect")
    return destination
