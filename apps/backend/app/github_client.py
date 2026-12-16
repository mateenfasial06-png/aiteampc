from __future__ import annotations

import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import keyring

SERVICE = "AIArmy.Local.GitHub"
_ACCOUNT = "personal_access_token"
_REPO_PART = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")


def save_token(token: str) -> None:
    value = token.strip()
    if not value or len(value) > 512:
        raise ValueError("GitHub token must contain 1-512 characters.")
    keyring.set_password(SERVICE, _ACCOUNT, value)


def token_configured() -> bool:
    return bool(keyring.get_password(SERVICE, _ACCOUNT))


def _get_token() -> str:
    token = keyring.get_password(SERVICE, _ACCOUNT)
    if not token:
        raise ValueError("No GitHub token is saved on this PC.")
    return token


def _github_get(path: str) -> dict:
    if not path.startswith("/") or ".." in path.split("/"):
        raise ValueError("Invalid GitHub API path.")
    request = Request(
        "https://api.github.com" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {_get_token()}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "AI-Army-Local",
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise ValueError("GitHub rejected this token or its permissions.") from exc
        if exc.code == 404:
            raise ValueError("GitHub repository or file was not found, or access is not permitted.") from exc
        raise ValueError(f"GitHub API returned HTTP {exc.code}.") from exc
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ValueError("Could not reach GitHub or read its response.") from exc


def test_connection() -> dict:
    user = _github_get("/user")
    return {"connected": True, "login": str(user.get("login", ""))}


def get_repository(owner: str, repo: str) -> dict:
    if not _REPO_PART.fullmatch(owner) or not _REPO_PART.fullmatch(repo):
        raise ValueError("Invalid GitHub owner or repository name.")
    data = _github_get(f"/repos/{owner}/{repo}")
    return {
        "full_name": data.get("full_name"),
        "description": data.get("description"),
        "default_branch": data.get("default_branch"),
        "private": bool(data.get("private")),
        "html_url": data.get("html_url"),
        "permissions": data.get("permissions") or {},
    }


def get_repository_contents(owner: str, repo: str, path: str = "") -> dict | list:
    if not _REPO_PART.fullmatch(owner) or not _REPO_PART.fullmatch(repo):
        raise ValueError("Invalid GitHub owner or repository name.")
    clean = path.strip("/")
    if clean and any(part in ("", ".", "..") for part in clean.split("/")):
        raise ValueError("Invalid repository file path.")
    suffix = "/" + clean if clean else ""
    data = _github_get(f"/repos/{owner}/{repo}/contents{suffix}")
    if isinstance(data, list):
        return [
            {"name": item.get("name"), "path": item.get("path"), "type": item.get("type"), "size": item.get("size")}
            for item in data[:100]
        ]
    return {
        "name": data.get("name"),
        "path": data.get("path"),
        "type": data.get("type"),
        "size": data.get("size"),
        "download_url": data.get("download_url"),
        "html_url": data.get("html_url"),
    }
