"""End-to-end tests: real HTTP against a real (temporary) SQLite database."""

from __future__ import annotations

import time


def test_comment_is_created_and_watchers_and_mentions_are_notified(client):
    status, body, _ = client.request("POST", "/projects/WEB/issues/3/comments", "tok-bob", {"body": "Looks fine to me, @dana?"})
    assert status == 201
    assert body["author"] == "bob" and body["state"] == "visible" and body["issue"] == "WEB-3"
    client.drain()
    notified = client.rows("SELECT u.login FROM notifications n JOIN users u ON u.id = n.user_id ORDER BY u.login")
    assert notified == [("alice",), ("carol",), ("dana",)]
    assert ("bob",) in client.rows("SELECT u.login FROM watchers w JOIN users u ON u.id = w.user_id WHERE w.issue_id = 3")
    assert client.rows("SELECT comment_count FROM issues WHERE id = 3") == [(3,)]


def test_empty_comment_is_rejected(client):
    status, body, _ = client.request("POST", "/projects/WEB/issues/3/comments", "tok-bob", {"body": "   "})
    assert status == 422 and body == {"error": "body is required"}


def test_viewer_cannot_comment(client):
    status, _, _ = client.request("POST", "/projects/WEB/issues/3/comments", "tok-carol", {"body": "hi"})
    assert status == 403


def test_non_member_gets_404_not_403(client):
    status, body, _ = client.request("POST", "/projects/WEB/issues/3/comments", "tok-erin", {"body": "hi"})
    assert status == 404 and body == {"error": "no such project"}


def test_missing_or_bad_token_is_401(client):
    assert client.request("GET", "/projects/WEB/issues", token=None)[0] == 401
    assert client.request("GET", "/projects/WEB/issues", token="tok-nobody")[0] == 401


def test_comment_with_a_link_is_held_in_a_moderated_project(client):
    status, body, _ = client.request("POST", "/projects/OPS/issues/1/comments", "tok-erin",
                                     {"body": "Runbook: https://wiki.example.com/tls"})
    assert status == 202 and body["state"] == "held"
    time.sleep(0.3)
    assert client.rows("SELECT COUNT(*) FROM outbox") == [(0,)]


def test_global_moderation_setting_applies_to_projects_without_their_own(make_client):
    c = make_client(moderation="links")
    status, body, _ = c.request("POST", "/projects/WEB/issues/3/comments", "tok-bob", {"body": "see http://example.com"})
    assert status == 202 and body["state"] == "held"


def test_repeated_idempotency_key_replays_the_first_response(client):
    first = client.request("POST", "/projects/WEB/issues/3/comments", "tok-bob", {"body": "once"}, {"Idempotency-Key": "k1"})
    time.sleep(0.1)
    second = client.request("POST", "/projects/WEB/issues/3/comments", "tok-bob", {"body": "once"}, {"Idempotency-Key": "k1"})
    assert first[0] == second[0] == 201
    assert second[1] == first[1] and second[2].get("Idempotent-Replay") == "true"
    assert client.rows("SELECT COUNT(*) FROM comments WHERE body = 'once'") == [(1,)]


def test_closing_an_issue_notifies_watchers_and_assignee(client):
    status, body, _ = client.request("PATCH", "/projects/WEB/issues/2", "tok-alice", {"status": "closed"})
    assert status == 200 and body["status"] == "closed"
    client.drain()
    assert client.rows("SELECT u.login, n.text FROM notifications n JOIN users u ON u.id = n.user_id ORDER BY u.login") == [
        ("carol", "alice closed WEB-2"), ("dana", "alice closed WEB-2")]


def test_closing_a_closed_issue_changes_nothing(client):
    status, body, _ = client.request("PATCH", "/projects/WEB/issues/4", "tok-bob", {"status": "closed"})
    assert status == 200 and body["status"] == "closed"
    assert client.rows("SELECT COUNT(*) FROM outbox") == [(0,)]


def test_list_issues_pages_by_number(client):
    status, page1, _ = client.request("GET", "/projects/WEB/issues?limit=2", "tok-carol")
    assert status == 200
    assert [i["key"] for i in page1["items"]] == ["WEB-1", "WEB-2"] and page1["next_cursor"] == 2
    _, page2, _ = client.request("GET", "/projects/WEB/issues?limit=2&cursor=2", "tok-carol")
    assert [i["key"] for i in page2["items"]] == ["WEB-3", "WEB-5"] and page2["next_cursor"] is None
    assert page1["items"][0]["labels"] == ["auth", "bug"] and page1["items"][0]["assignee"] == "bob"


def test_list_comments_shows_held_comments_only_to_maintainers(client):
    client.request("POST", "/projects/OPS/issues/1/comments", "tok-erin", {"body": "see https://example.com"})
    client.request("POST", "/projects/OPS/issues/1/comments", "tok-erin", {"body": "plain text"})
    _, as_member, _ = client.request("GET", "/projects/OPS/issues/1/comments", "tok-erin")
    _, as_maintainer, _ = client.request("GET", "/projects/OPS/issues/1/comments", "tok-alice")
    assert [c["body"] for c in as_member["items"]] == ["plain text"]
    assert len(as_maintainer["items"]) == 2


def test_unknown_route_and_wrong_method(client):
    assert client.request("GET", "/nope", "tok-bob")[0] == 404
    assert client.request("GET", "/projects/WEB/issues/2", "tok-bob")[0] == 405
