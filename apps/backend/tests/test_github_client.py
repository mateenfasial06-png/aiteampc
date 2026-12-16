from app import github_client


def test_github_token_is_saved_in_os_keyring(monkeypatch):
    saved = {}
    monkeypatch.setattr(
        github_client.keyring,
        "set_password",
        lambda service, account, value: saved.update({(service, account): value}),
    )
    monkeypatch.setattr(
        github_client.keyring,
        "get_password",
        lambda service, account: saved.get((service, account)),
    )

    github_client.save_token("ghp_example_read_only_token")
    assert github_client.token_configured() is True
    assert saved[(github_client.SERVICE, "personal_access_token")] == "ghp_example_read_only_token"


def test_github_repository_lookup_is_read_only_and_returns_safe_fields(monkeypatch):
    monkeypatch.setattr(github_client, "_github_get", lambda path: {
        "full_name": "owner/repo",
        "description": "Demo",
        "default_branch": "main",
        "private": True,
        "html_url": "https://github.com/owner/repo",
        "permissions": {"pull": True, "push": False},
        "secret_value": "must_not_be_returned",
    })

    result = github_client.get_repository("owner", "repo")
    assert result["full_name"] == "owner/repo"
    assert result["permissions"]["push"] is False
    assert "secret_value" not in result


def test_github_repository_path_traversal_is_rejected():
    try:
        github_client.get_repository_contents("owner", "repo", "../secrets")
    except ValueError as exc:
        assert "path" in str(exc).lower()
    else:
        raise AssertionError("Path traversal must be rejected")
