from __future__ import annotations

from app.skill_loader import get_agent_skill, list_agent_skills


EXPECTED_AGENTS = {
    "maximus", "falcon", "blaze", "ares", "titan",
    "axel", "hunter", "nolan", "orion",
}


def test_all_nine_agents_have_bounded_department_workflows():
    departments = list_agent_skills()
    assert {item["id"] for item in departments} == EXPECTED_AGENTS
    assert sum(len(item["workflows"]) for item in departments) == 18

    for department in departments:
        assert len(department["workflows"]) == 2
        for workflow in department["workflows"]:
            assert workflow["id"]
            assert workflow["title"]
            assert 2 <= len(workflow["steps"]) <= 8
            assert workflow["deliverable"]
            assert workflow["guardrails"]


def test_agent_detail_includes_workflow_process_and_guardrails():
    skill = get_agent_skill("hunter")
    assert skill["title"] == "Business Development"
    assert {item["id"] for item in skill["workflows"]} == {
        "lead-research", "outreach-draft"
    }
    assert all(item["guardrails"] for item in skill["workflows"])


def test_unknown_agent_has_no_department_workflow():
    try:
        get_agent_skill("unknown-agent")
    except ValueError as exc:
        assert "No skills are configured" in str(exc)
    else:
        raise AssertionError("Unknown agent must not receive a workflow.")
