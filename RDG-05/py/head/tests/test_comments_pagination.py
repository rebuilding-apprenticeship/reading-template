"""Pagination of GET /projects/{key}/issues/{number}/comments."""

from __future__ import annotations


def _post(client, n: int) -> None:
    for i in range(n):
        status, _, _ = client.request("POST", "/projects/WEB/issues/1/comments", "tok-bob", {"body": f"comment {i}"})
        assert status == 201


def test_first_page_has_limit_items_and_a_next_token(client):
    _post(client, 5)
    status, body, _ = client.request("GET", "/projects/WEB/issues/1/comments?limit=2", "tok-carol")
    assert status == 200
    assert [c["body"] for c in body["items"]] == ["comment 0", "comment 1"]
    assert body["next"]


def test_no_next_token_when_everything_fits(client):
    _post(client, 3)
    _, body, _ = client.request("GET", "/projects/WEB/issues/1/comments?limit=10", "tok-carol")
    assert len(body["items"]) == 3
    assert body["next"] is None


def test_default_page_size(client):
    _post(client, 3)
    _, body, _ = client.request("GET", "/projects/WEB/issues/1/comments", "tok-carol")
    assert len(body["items"]) == 3 and body["next"] is None


def test_desc_order_returns_newest_first(client):
    _post(client, 3)
    _, body, _ = client.request("GET", "/projects/WEB/issues/1/comments?order=desc&limit=2", "tok-carol")
    assert [c["body"] for c in body["items"]] == ["comment 2", "comment 1"]


def test_unknown_order_is_rejected(client):
    status, _, _ = client.request("GET", "/projects/WEB/issues/1/comments?order=sideways", "tok-carol")
    assert status == 422


def test_garbage_page_token_is_a_400(client):
    status, body, _ = client.request("GET", "/projects/WEB/issues/1/comments?page_token=%%%", "tok-carol")
    assert status == 400 and body == {"error": "invalid page_token"}
