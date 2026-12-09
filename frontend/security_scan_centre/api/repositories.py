
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from security_scan_centre.backend.repository import (
    open_severity_counts,
    resolve_repo_path,
)

from security_scan_centre.config import settings
from security_scan_centre.database import get_db
from security_scan_centre.models import Repository

from security_scan_centre.schemas.repository import (
    RepositoryCreate,
    RepositoryOut,
)


router = APIRouter(
    prefix="/api/repositories",
    tags=["Repository Hub"]
)


# Accept standard HTTPS GitHub repository URLs.
GITHUB_URL = re.compile(
    r"https://github\.com/"
    r"([A-Za-z0-9-]+)/"
    r"([A-Za-z0-9_.-]+?)"
    r"(?:\.git)?/?"
)


def github_details(url: str):

    match = GITHUB_URL.fullmatch(url.strip())

    if not match:
        raise HTTPException(
            status_code=400,
            detail=(
                "Enter a valid GitHub repository URL, "
                "such as https://github.com/owner/repo"
            )
        )

    owner = match.group(1)
    folder_name = match.group(2)

    if folder_name in (".", "..") or folder_name.endswith("."):
        raise HTTPException(
            status_code=400,
            detail="Invalid repository folder name"
        )

    clone_url = (
        f"https://github.com/{owner}/{folder_name}.git"
    )

    return clone_url, folder_name


def clone_repository(url: str, folder_name: str):

    # Find Git on the current computer.
    git = shutil.which("git")

    if git is None:
        raise HTTPException(
            status_code=500,
            detail="Git is not installed or is not on PATH"
        )

    # Automatically locate the local repos folder.
    base = Path(settings.REPOS_DIR).resolve()

    destination = base / folder_name

    # Prevent paths outside the repos directory.
    if not destination.resolve().is_relative_to(base):
        raise HTTPException(
            status_code=400,
            detail="Invalid repository destination"
        )

    # Never overwrite an existing repository.
    if destination.exists() or destination.is_symlink():
        raise HTTPException(
            status_code=409,
            detail=(
                f"Repository folder '{folder_name}' "
                "already exists"
            )
        )

    # Prevent interactive Git login prompts.
    env = dict(os.environ)

    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GCM_INTERACTIVE"] = "Never"

    env.pop("GIT_ASKPASS", None)
    env.pop("SSH_ASKPASS", None)

    try:
        base.mkdir(parents=True, exist_ok=True)

        # Clone into a temporary directory first.
        # Failed downloads will not leave incomplete repositories.
        with tempfile.TemporaryDirectory(
            prefix=".clone-",
            dir=base
        ) as temporary:

            checkout = Path(temporary) / "checkout"

            result = subprocess.run(
                [
                    git,
                    "-c", "credential.helper=",
                    "-c", "core.askPass=",
                    "-c", "protocol.file.allow=never",
                    "-c", "protocol.ext.allow=never",
                    "-c", "http.followRedirects=false",
                    "clone",
                    "--depth", "1",
                    "--no-recurse-submodules",
                    "--",
                    url,
                    str(checkout),
                ],
                capture_output=True,
                text=True,
                timeout=180,
                shell=False,
                env=env,
            )

            if result.returncode != 0:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Unable to clone GitHub repository. "
                        "Check the URL, repository visibility "
                        "and internet connection."
                    )
                )

            if destination.exists() or destination.is_symlink():
                raise HTTPException(
                    status_code=409,
                    detail="Repository folder already exists"
                )

            checkout.rename(destination)

    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            status_code=504,
            detail="Repository cloning timed out"
        ) from exc

    except OSError as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to create the repository folder"
        ) from exc

    return resolve_repo_path(folder_name)


def to_out(
    db: Session,
    repo: Repository
) -> RepositoryOut:

    counts = open_severity_counts(db, repo.id)

    return RepositoryOut(
        id=repo.id,
        name=repo.name,
        path=repo.path,
        health_score=repo.health_score,
        status=repo.status,
        last_scan_at=repo.last_scan_at,
        open_vulnerabilities=sum(counts.values()),
        by_severity=counts,
    )


@router.post(
    "",
    response_model=RepositoryOut,
    status_code=201
)
def add_repository(
    data: RepositoryCreate,
    db: Session = Depends(get_db)
):

    name = data.name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Repository name is required"
        )

    # Check whether the name is already registered.
    existing = db.query(Repository).filter(
        Repository.name == name
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="A repository with this name already exists"
        )

    # -----------------------------------
    # GITHUB REPOSITORY
    # -----------------------------------

    if data.url:

        clone_url, folder_name = github_details(data.url)

        existing_path = db.query(Repository).filter(
            Repository.path == folder_name
        ).first()

        if existing_path:
            raise HTTPException(
                status_code=409,
                detail="This repository is already registered"
            )

        path = clone_repository(
            clone_url,
            folder_name
        )

    # -----------------------------------
    # EXISTING LOCAL REPOSITORY
    # -----------------------------------

    else:

        try:
            path = resolve_repo_path(data.path)

        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=str(exc)
            ) from exc

    # Store the relative path, not a Windows absolute path.
    relative_path = path.relative_to(
        Path(settings.REPOS_DIR).resolve()
    ).as_posix()

    existing_path = db.query(Repository).filter(
        Repository.path == relative_path
    ).first()

    if existing_path:
        raise HTTPException(
            status_code=409,
            detail="This repository folder is already registered"
        )

    # Create the database record.
    repo = Repository(
        name=name,
        path=relative_path,
        health_score=100,
        status="Not scanned",
    )

    try:
        db.add(repo)
        db.commit()

    except IntegrityError as exc:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Repository registration conflict"
        ) from exc

    db.refresh(repo)

    return to_out(db, repo)


@router.get(
    "",
    response_model=list[RepositoryOut]
)
def list_repositories(
    db: Session = Depends(get_db)
):

    return [
        to_out(db, repo)
        for repo in db.query(Repository)
        .order_by(Repository.name)
        .all()
    ]


@router.get(
    "/{repo_id}",
    response_model=RepositoryOut
)
def get_repository(
    repo_id: int,
    db: Session = Depends(get_db)
):

    repo = db.get(Repository, repo_id)

    if not repo:
        raise HTTPException(
            status_code=404,
            detail="Repository not found"
        )

    return to_out(db, repo)
