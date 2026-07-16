def test_unauthenticated_request_rejected(client):
    resp = client.post("/v1/chat/completions", json={"model": "ollama/llama3.2", "messages": [{"role": "user", "content": "hi"}]})
    assert resp.status_code == 401


def test_invalid_key_rejected(client):
    resp = client.post(
        "/v1/chat/completions",
        headers={"Authorization": "Bearer sk-gw-not-a-real-key"},
        json={"model": "ollama/llama3.2", "messages": [{"role": "user", "content": "hi"}]},
    )
    assert resp.status_code == 401


def test_admin_key_can_issue_team_keys(client, admin_key):
    resp = client.post(
        "/admin/keys",
        headers={"Authorization": f"Bearer {admin_key}"},
        json={"team_name": "growth-team", "rate_limit_rpm": 10, "budget_limit_usd": 1.0},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["api_key"].startswith("sk-gw-")
    assert body["team_name"] == "growth-team"


def test_non_admin_key_cannot_hit_admin_routes(client, admin_key):
    created = client.post(
        "/admin/keys",
        headers={"Authorization": f"Bearer {admin_key}"},
        json={"team_name": "growth-team"},
    ).json()

    resp = client.get("/admin/keys", headers={"Authorization": f"Bearer {created['api_key']}"})
    assert resp.status_code == 403
