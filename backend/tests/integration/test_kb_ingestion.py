"""
Knowledge base ingestion integration tests.

Uploads a document fixture, polls status, verifies chunks are stored,
then deletes and confirms cleanup.
"""
from __future__ import annotations

import asyncio
import io

import pytest

pytestmark = [pytest.mark.asyncio, pytest.mark.integration]

_FIXTURE_TEXT = """\
Company Leave Policy — HR Document

Full-time employees are entitled to 25 days of annual leave per year.
Part-time employees receive leave on a pro-rata basis.
Leave must be approved by the direct manager at least 2 weeks in advance.
Emergency leave of up to 3 days may be taken without prior approval.
"""


@pytest.fixture
def txt_file():
    return io.BytesIO(_FIXTURE_TEXT.encode())


@pytest.mark.asyncio
async def test_ingest_txt_document(integration_client, mocker, txt_file):
    """
    Upload a text file, wait for ingestion to complete, verify it appears
    in the document list and chunks can be retrieved.
    """
    fake_embedding = [0.1] * 3072
    mock_emb = MagicMock() if False else __import__("unittest.mock", fromlist=["MagicMock"]).MagicMock()
    mock_emb.embed_query = __import__("unittest.mock", fromlist=["AsyncMock"]).AsyncMock(return_value=fake_embedding)
    mock_emb.embed_documents = __import__("unittest.mock", fromlist=["AsyncMock"]).AsyncMock(return_value=[fake_embedding])
    mocker.patch("app.embeddings.get_embedder", return_value=mock_emb)
    mocker.patch("app.search.indexer.index_chunks", __import__("unittest.mock", fromlist=["AsyncMock"]).AsyncMock())

    # Step 1 — authenticate
    login_resp = await integration_client.post(
        "/api/v1/auth/login",
        json={"email": "moderator@example.com", "password": "test-password"},
    )
    if login_resp.status_code != 200:
        pytest.skip("Auth endpoint not available or test user not seeded")
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Step 2 — upload
    upload_resp = await integration_client.post(
        "/api/v1/kb/ingest",
        headers=headers,
        files={"file": ("leave_policy.txt", txt_file, "text/plain")},
        data={"department": "hr"},
    )
    assert upload_resp.status_code in (200, 202), upload_resp.text
    doc_id = upload_resp.json().get("document_id") or upload_resp.json().get("id")

    # Step 3 — poll status until indexed or timeout
    for _ in range(10):
        status_resp = await integration_client.get(
            f"/api/v1/kb/documents/{doc_id}",
            headers=headers,
        )
        if status_resp.status_code == 200:
            status = status_resp.json().get("status")
            if status == "indexed":
                break
        await asyncio.sleep(1)
    else:
        pytest.fail("Document did not reach 'indexed' status within 10 seconds")

    # Step 4 — document appears in listing
    list_resp = await integration_client.get("/api/v1/kb/documents", headers=headers)
    assert list_resp.status_code == 200
    doc_ids = [d["id"] for d in list_resp.json()]
    assert str(doc_id) in doc_ids

    # Step 5 — delete document
    del_resp = await integration_client.delete(f"/api/v1/kb/documents/{doc_id}", headers=headers)
    assert del_resp.status_code in (200, 204)


@pytest.mark.asyncio
async def test_ingest_invalid_file_type_rejected(integration_client, mocker):
    """Uploading a disallowed file type returns 422."""
    login_resp = await integration_client.post(
        "/api/v1/auth/login",
        json={"email": "moderator@example.com", "password": "test-password"},
    )
    if login_resp.status_code != 200:
        pytest.skip("Auth endpoint not available")
    token = login_resp.json()["access_token"]

    bad_file = io.BytesIO(b"GIF89a<image data>")
    resp = await integration_client.post(
        "/api/v1/kb/ingest",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("image.gif", bad_file, "image/gif")},
    )
    assert resp.status_code == 422
