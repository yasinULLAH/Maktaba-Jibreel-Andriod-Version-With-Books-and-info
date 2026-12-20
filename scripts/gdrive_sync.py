#!/usr/bin/env python3
"""Incremental Google Drive sync for THIS repository's tracked files (via rclone).

Only new or modified files are uploaded on every run:

* Regular git files are compared by size + MD5 against Drive metadata.
* Git LFS files are compared using their LFS pointer (oid + size) and a small
  ``.gdrive-sync-state.json`` file stored on Drive. LFS content is downloaded
  (``git lfs pull``) ONLY for files whose oid actually changed, so repeat runs
  use almost no Git LFS bandwidth.

Environment variables (all optional except where noted):
  GDRIVE_REMOTE             rclone remote name              (default: gdrive)
  GDRIVE_BASE_FOLDER        Drive folder holding projects   (required)
  GDRIVE_PROJECT_SUBFOLDER  sub-folder for this project     (required)
  DRY_RUN                   "1"/"true" => print plan only
  DELETE_REMOTE             "1"/"true" => also delete files removed locally
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

STATE_FILENAME = ".gdrive-sync-state.json"
LFS_POINTER_PREFIX = b"version https://git-lfs.github.com/spec/v1"

RCLONE_UPLOAD_FLAGS = [
    "--fast-list",
    "--transfers=8",
    "--checkers=32",
    "--drive-chunk-size=128M",
    "--drive-upload-cutoff=128M",
    "--retries=5",
    "--low-level-retries=20",
    "--stats=30s",
    "--stats-one-line",
    "-v",
]


def truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def log(msg: str) -> None:
    print(msg, flush=True)


def run(cmd: list[str], *, capture: bool = True, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        cmd,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"Command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"stdout: {(proc.stdout or '').strip()[-2000:]}\n"
            f"stderr: {(proc.stderr or '').strip()[-2000:]}"
        )
    return proc


def git_tracked_files() -> list[str]:
    """All files tracked by git (worktree paths, POSIX separators)."""
    out = run(["git", "ls-files", "-z"]).stdout
    files = [p for p in out.split("\0") if p and p != STATE_FILENAME]
    return [p for p in files if os.path.lexists(p)]


def inspect_file(path: str) -> dict:
    """Return {'kind': 'lfs'|'git', 'size': int, 'oid': str|None} without full read for LFS."""
    with open(path, "rb") as fh:
        head = fh.read(1024)
    if head.startswith(LFS_POINTER_PREFIX):
        oid = size = None
        for line in head.decode("utf-8", "replace").splitlines():
            if line.startswith("oid sha256:"):
                oid = line.split(":", 1)[1].strip()
            elif line.startswith("size "):
                size = int(line.split(" ", 1)[1].strip())
        if oid and size is not None:
            return {"kind": "lfs", "size": size, "oid": oid}
    st = os.stat(path)
    return {"kind": "git", "size": st.st_size, "oid": None}


def local_md5(path: str) -> str:
    digest = hashlib.md5(usedforsecurity=False)
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def rclone_lsjson(remote_path: str) -> dict[str, dict]:
    proc = run(
        [
            "rclone",
            "lsjson",
            "-R",
            "--files-only",
            "--fast-list",
            "--hash",
            "--no-mimetype",
            "--no-modtime",
            remote_path,
        ],
        check=False,
    )
    if proc.returncode != 0:
        blob = f"{proc.stdout}\n{proc.stderr}".lower()
        if any(s in blob for s in ("not found", "404", "doesn't exist", "does not exist", "directory not found")):
            return {}
        raise RuntimeError(f"rclone lsjson failed for {remote_path}:\n{proc.stderr}")
    entries = json.loads(proc.stdout or "[]")
    return {e["Path"]: e for e in entries if not e.get("IsDir")}


def rclone_read_text(remote_file: str) -> str | None:
    proc = run(["rclone", "cat", remote_file], check=False)
    if proc.returncode != 0:
        return None
    return proc.stdout


def git_lfs_pull(paths: list[str]) -> None:
    """Download LFS content only for the given repo-relative paths."""
    # --include takes comma separated glob patterns; batch to keep argv small.
    batch: list[str] = []
    size = 0
    batches: list[list[str]] = []
    for p in paths:
        if size + len(p) > 12000 and batch:
            batches.append(batch)
            batch, size = [], 0
        batch.append(p)
        size += len(p) + 1
    if batch:
        batches.append(batch)
    for i, group in enumerate(batches, 1):
        log(f"  git lfs pull batch {i}/{len(batches)} ({len(group)} files)")
        run(["git", "lfs", "pull", f"--include={','.join(group)}"], capture=False, check=True)
    def still_pointer(p: str) -> bool:
        try:
            with open(p, "rb") as fh:
                return fh.read(64).startswith(LFS_POINTER_PREFIX)
        except OSError:
            return True

    missing = [p for p in paths if still_pointer(p)]
    if missing:
        raise RuntimeError(f"Git LFS pull did not materialize {len(missing)} file(s), e.g. {missing[:3]}")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    remote = os.environ.get("GDRIVE_REMOTE", "gdrive").strip() or "gdrive"
    base = os.environ.get("GDRIVE_BASE_FOLDER", "").strip().strip("/")
    project = os.environ.get("GDRIVE_PROJECT_SUBFOLDER", "").strip().strip("/")
    dry_run = truthy(os.environ.get("DRY_RUN"))
    delete_remote = truthy(os.environ.get("DELETE_REMOTE"))

    if not base or not project:
        log("ERROR: GDRIVE_BASE_FOLDER and GDRIVE_PROJECT_SUBFOLDER must be set")
        return 2

    dest = f"{remote}:{base}/{project}"
    log(f"Sync target : {dest}")
    log(f"Mode        : {'DRY RUN' if dry_run else 'UPLOAD'} (delete_remote={delete_remote})")

    # 1. Local inventory (no LFS download needed)
    tracked = git_tracked_files()
    local: dict[str, dict] = {}
    for path in tracked:
        local[path.replace(os.sep, "/")] = {**inspect_file(path), "fs_path": path}
    lfs_total = sum(1 for v in local.values() if v["kind"] == "lfs")
    bytes_total = sum(v["size"] for v in local.values())
    log(f"Local files : {len(local)} tracked ({lfs_total} LFS, {bytes_total / 1048576:.1f} MiB)")

    # 2. Remote inventory + LFS state
    remote_entries = rclone_lsjson(dest)
    state_raw = rclone_read_text(f"{dest}/{STATE_FILENAME}") if STATE_FILENAME in remote_entries else None
    try:
        lfs_state: dict[str, str] = json.loads(state_raw) if state_raw else {}
    except json.JSONDecodeError:
        lfs_state = {}
    log(f"Remote files: {len(remote_entries)}")

    # 3. Plan
    to_upload: list[str] = []          # repo-relative POSIX paths
    lfs_to_pull: list[str] = []
    changed_bytes = 0
    new_lfs_state: dict[str, str] = {}

    for rel, info in sorted(local.items()):
        remote = remote_entries.get(rel)
        changed = False
        if remote is None:
            changed = True
        elif int(remote.get("Size", -1)) != info["size"]:
            changed = True
        elif info["kind"] == "lfs":
            # Content changed if pointer oid differs from what was uploaded before
            if lfs_state.get(rel) != info["oid"]:
                changed = True
        else:
            remote_md5 = (remote.get("Hashes") or {}).get("md5", "").lower()
            if not remote_md5 or remote_md5 != local_md5(info["fs_path"]):
                changed = True

        if info["kind"] == "lfs":
            new_lfs_state[rel] = info["oid"]  # will be recorded after successful upload
        elif rel in lfs_state:
            # Working tree has materialized LFS content locally: keep existing recorded oid
            new_lfs_state[rel] = lfs_state[rel]
        if changed:
            to_upload.append(rel)
            changed_bytes += info["size"]
            if info["kind"] == "lfs":
                lfs_to_pull.append(rel)

    # Remote files to delete (optional)
    to_delete = []
    if delete_remote:
        to_delete = sorted(p for p in remote_entries if p not in local and p != STATE_FILENAME)

    log(f"New/updated : {len(to_upload)} files ({changed_bytes / 1048576:.1f} MiB), of which {len(lfs_to_pull)} LFS")
    if to_delete:
        log(f"Removed     : {len(to_delete)} remote files (delete_remote enabled)")
    for rel in to_upload[:25]:
        log(f"  + {rel} ({local[rel]['size'] / 1048576:.2f} MiB, {local[rel]['kind']})")
    if len(to_upload) > 25:
        log(f"  ... and {len(to_upload) - 25} more")

    summary = {
        "target": dest,
        "dry_run": dry_run,
        "tracked_files": len(local),
        "lfs_files": lfs_total,
        "uploaded_files": 0 if dry_run else len(to_upload),
        "planned_files": len(to_upload),
        "uploaded_mib": round(0 if dry_run else changed_bytes / 1048576, 2),
        "lfs_pulled_files": 0 if dry_run else len(lfs_to_pull),
        "deleted_files": 0 if dry_run else len(to_delete),
    }

    if dry_run:
        log("DRY RUN: nothing uploaded.")
        emit_summary(summary)
        return 0

    # 4. Pull only the LFS files that changed
    if lfs_to_pull:
        log(f"Pulling {len(lfs_to_pull)} changed LFS file(s)...")
        git_lfs_pull(lfs_to_pull)

    # 5. Upload changed files through a symlink staging tree
    if to_upload:
        stage = tempfile.mkdtemp(prefix="gdrive-sync-")
        try:
            for rel in to_upload:
                src = os.path.abspath(local[rel]["fs_path"])
                dst = os.path.join(stage, *rel.split("/"))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                try:
                    os.symlink(src, dst)
                except OSError:
                    shutil.copy2(src, dst)
            log(f"Uploading {len(to_upload)} file(s) ({changed_bytes / 1048576:.1f} MiB)...")
            cmd = ["rclone", "copy", stage, dest, "--copy-links", *RCLONE_UPLOAD_FLAGS]
            run(cmd, capture=False, check=True)
        finally:
            shutil.rmtree(stage, ignore_errors=True)

    # 6. Delete remote files removed locally (optional)
    if to_delete:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False, suffix=".txt") as fh:
            fh.write("\n".join(to_delete) + "\n")
            list_file = fh.name
        try:
            log(f"Deleting {len(to_delete)} remote file(s)...")
            run(["rclone", "delete", dest, "--files-from-raw", list_file, "--fast-list"], capture=False, check=True)
        finally:
            os.unlink(list_file)

    # 7. Persist LFS oid state on Drive (only when it changed)
    if new_lfs_state != lfs_state:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False, suffix=".json") as fh:
            json.dump(new_lfs_state, fh, ensure_ascii=False, indent=0, sort_keys=True)
            state_file = fh.name
        try:
            log("Updating remote sync state...")
            run(
                ["rclone", "copyto", state_file, f"{dest}/{STATE_FILENAME}", "--fast-list", "--retries=5"],
                capture=False,
                check=True,
            )
        finally:
            os.unlink(state_file)

    log("Sync complete.")
    emit_summary(summary)
    return 0


def emit_summary(data: dict) -> None:
    log(json.dumps(data, ensure_ascii=False))
    out = os.environ.get("GITHUB_STEP_SUMMARY")
    if not out:
        return
    icon = "🧪" if data["dry_run"] else "✅"
    lines = [
        f"### {icon} Google Drive sync — `{data['target']}`",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Tracked files scanned | {data['tracked_files']} ({data['lfs_files']} LFS) |",
        f"| New/updated files | {data['planned_files']} ({data['uploaded_mib']} MiB) |",
        f"| LFS files fetched | {data['lfs_pulled_files']} |",
        f"| Remote files deleted | {data['deleted_files']} |",
        f"| Mode | {'dry run' if data['dry_run'] else 'upload'} |",
        "",
    ]
    try:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
    except OSError:
        pass


if __name__ == "__main__":
    sys.exit(main())
