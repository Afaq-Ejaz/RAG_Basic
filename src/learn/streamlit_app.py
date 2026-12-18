import asyncio
from pathlib import Path
import time

import streamlit as st
import inngest
from dotenv import load_dotenv
import os
import requests
import uuid
from learn.config import UPLOAD_DIR, MAX_UPLOAD_BYTES, MAX_QUESTION_CHARS, MAX_TOP_K

load_dotenv()


def _run_async(coro):
    """Run an async coroutine safely, even when an event loop is already running (e.g. inside Streamlit)."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()

st.set_page_config(page_title="RAG Ingest PDF", page_icon="📄", layout="centered")


@st.cache_resource
def get_inngest_client() -> inngest.Inngest:
    return inngest.Inngest(app_id="rag_app", is_production=False)


def save_uploaded_pdf(file) -> Path:
    data = bytes(file.getbuffer())
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError(f"File too large (max {MAX_UPLOAD_BYTES // 1024 // 1024} MB)")
    if not data.startswith(b"%PDF-"):
        raise ValueError("File is not a valid PDF")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    # Random server-side name: no client-controlled path, no overwrites.
    file_path = UPLOAD_DIR / f"{uuid.uuid4().hex}.pdf"
    file_path.write_bytes(data)
    return file_path


async def send_rag_ingest_event(pdf_path: Path, original_name: str) -> None:
    client = get_inngest_client()
    await client.send(
        inngest.Event(
            name="rag/ingest_pdf",
            data={
                "pdf_path": pdf_path.name,
                "source_id": original_name,
            },
        )
    )


st.title("Upload a PDF to Ingest")
uploaded = st.file_uploader("Choose a PDF", type=["pdf"], accept_multiple_files=False)

if uploaded is not None:
    try:
        with st.spinner("Uploading and triggering ingestion..."):
            path = save_uploaded_pdf(uploaded)
            _run_async(send_rag_ingest_event(path, Path(uploaded.name).name))
            time.sleep(0.3)
        st.success(f"Triggered ingestion for: {Path(uploaded.name).name}")
        st.caption("You can upload another PDF if you like.")
    except ValueError as e:
        st.error(str(e))
    except Exception:
        st.error("Could not start ingestion. Please try again.")

st.divider()
st.title("Ask a question about your PDFs")


async def send_rag_query_event(question: str, top_k: int) -> str:
    client = get_inngest_client()
    result = await client.send(
        inngest.Event(
            name="rag/query_pdf_ai",
            data={
                "question": question,
                "top_k": top_k,
            },
        )
    )

    return result[0]


def _inngest_api_base() -> str:
    # Local dev server default; configurable via env
    return os.getenv("INNGEST_API_BASE", "http://127.0.0.1:8288/v1")


def fetch_runs(event_id: str) -> list[dict]:
    url = f"{_inngest_api_base()}/events/{event_id}/runs"
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    return data.get("data", [])


def wait_for_run_output(event_id: str, timeout_s: float = 120.0, poll_interval_s: float = 0.5) -> dict:
    start = time.time()
    last_status = None
    while True:
        runs = fetch_runs(event_id)
        if runs:
            run = runs[0]
            status = run.get("status")
            last_status = status or last_status
            if status in ("Completed", "Succeeded", "Success", "Finished"):
                return run.get("output") or {}
            if status in ("Failed", "Cancelled"):
                raise RuntimeError(f"Function run {status}")
        if time.time() - start > timeout_s:
            raise TimeoutError(f"Timed out waiting for run output (last status: {last_status})")
        time.sleep(poll_interval_s)


with st.form("rag_query_form"):
    question = st.text_input("Your question", max_chars=MAX_QUESTION_CHARS)
    top_k = st.number_input("How many chunks to retrieve", min_value=1, max_value=MAX_TOP_K, value=5, step=1)
    submitted = st.form_submit_button("Ask")

if submitted and question.strip():
    try:
        with st.spinner("Sending event and generating answer..."):
            event_id = _run_async(send_rag_query_event(question.strip(), int(top_k)))
            output = wait_for_run_output(event_id)
            answer = output.get("answer", "")
            sources = output.get("sources", [])
    except Exception:
        st.error("Could not get an answer. Please try again.")
        st.stop()

    st.subheader("Answer")
    st.write(answer or "(No answer)")
    if sources:
        st.caption("Sources")
        for s in sources:
            st.write(f"- {s}")
