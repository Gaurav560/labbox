from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlmodel import Session

from .. import containers, limits
from .. import workspace_files as wf
from ..slots import lab_open
from ..auth import get_current_user
from ..config import get_settings
from ..db import get_session
from ..labs import get_lab
from ..models import User, Workspace

router = APIRouter(prefix="/api/labs/{lab_id}/files", tags=["files"], dependencies=[Depends(lab_open)])


class FileContent(BaseModel):
    path: str
    content: str
    version: str | None = None


class FileSave(BaseModel):
    path: str
    content: str
    # The version the editor last had. If the file on disk is another one now (git merge, a formatter, a second window),
    # nothing is written and the answer is 409: an old text must not silently replace a newer one.
    base: str | None = None


class Saved(BaseModel):
    saved: bool
    bytes: int
    version: str | None = None


class NewEntry(BaseModel):
    path: str = Field(min_length=1)
    type: Literal["file", "dir"]


class RenameBody(BaseModel):
    from_: str = Field(alias="from", min_length=1)
    to: str = Field(min_length=1)


class Flag(BaseModel):
    created: bool | None = None
    renamed: bool | None = None
    deleted: bool | None = None


def workspace(lab_id: str, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> Workspace:
    """The current user's workspace for this lab. user_id always comes from the JWT."""
    return containers.get_workspace(session, user, get_lab(lab_id))


def active_workspace(ws: Workspace = Depends(workspace), session: Session = Depends(get_session)) -> Workspace:
    containers.touch(session, ws, force=False)
    return ws


def root(ws: Workspace) -> Path:
    return Path(ws.volume_path)


def today(ws: Workspace, path: str) -> str:
    """Where a file lives now. A page that was open while a release gave a chapter's folder another name (folder_was) goes on
    using the old one: what it saves must land in the learner's file, not in a second folder."""
    first, _, rest = path.partition("/")
    new = next((c.folder or c.id for c in get_lab(ws.lab_id).chapters if first in c.folder_was), None)
    return f"{new}/{rest}" if new and rest and not (root(ws) / first).exists() else path


# The tree is polled by the UI, so listing it does not count as activity for the idle reaper.
@router.get("", response_model=list[wf.FileNode], response_model_exclude_none=True)
def tree(ws: Workspace = Depends(workspace)) -> list[wf.FileNode]:
    return wf.list_tree(root(ws))


@router.get("/content", response_model=FileContent)
def read(path: str = Query(...), ws: Workspace = Depends(active_workspace)) -> FileContent:
    here = today(ws, path)
    version = wf.version(root(ws), here)  # before the text: a change in between is then noticed at the next look
    return FileContent(path=path, content=wf.read_file(root(ws), here, get_settings().MAX_FILE_BYTES), version=version)


@router.put("/content", response_model=Saved)
def write(body: FileSave, ws: Workspace = Depends(active_workspace)) -> Saved:
    limits.check_disk(ws.user_id)  # over the quota: saving is refused, deleting still works
    here = today(ws, body.path)
    if body.base is not None and wf.version(root(ws), here) != body.base:
        raise HTTPException(409, "The file was changed outside the editor")
    n = wf.write_file(root(ws), here, body.content, get_settings().MAX_FILE_BYTES)
    return Saved(saved=True, bytes=n, version=wf.version(root(ws), here))


@router.post("/new", response_model=Flag, response_model_exclude_none=True)
def new(body: NewEntry, ws: Workspace = Depends(active_workspace)) -> Flag:
    limits.check_disk(ws.user_id)
    wf.create(root(ws), body.path, body.type)
    return Flag(created=True)


@router.post("/rename", response_model=Flag, response_model_exclude_none=True)
def rename(body: RenameBody, ws: Workspace = Depends(active_workspace)) -> Flag:
    wf.rename(root(ws), body.from_, body.to)
    return Flag(renamed=True)


@router.delete("", response_model=Flag, response_model_exclude_none=True)
def delete(path: str = Query(...), ws: Workspace = Depends(active_workspace)) -> Flag:
    wf.delete(root(ws), path)
    return Flag(deleted=True)
