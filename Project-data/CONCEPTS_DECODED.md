# The Complete RAG Blueprint: Concepts Decoded

> **Welcome curious builder!**  
> You built this project following a tutorial, and now you want complete mastery over every single line, file, function, and keyword.  
> This guide is structured with **concise bullet points**, **visual flows**, and **zero fluffy paragraphs**. 
> Whenever an advanced term appears, you'll find a **clean one-liner definition** right there and in the jargon glossary at the end.

---

## 1. The Core Mental Model: What is RAG?

### The "Open-Book Exam" Analogy
* **Standard AI (ChatGPT / Gemini without RAG)**: A student taking a **closed-book exam**. It only knows what it memorized in training. If you ask about your private PDF, it hallucinates or says *"I don't know"*.
* **RAG (Retrieval-Augmented Generation)**: A student taking an **open-book exam**.
  * When you ask a question, the system searches your PDF first.
  * It pulls out only the relevant paragraphs.
  * It passes those paragraphs to Gemini and says: *"Answer using ONLY this reference material."*

> 💡 **RAG (One-Liner)**: A technique that gives an AI fresh, private facts by searching external documents before generating an answer.

---

### The Two Core Pipelines in Your App

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│ 1. INGESTION PIPELINE (Offline / Upload Time)                                │
│ PDF Upload ──► Extract Text ──► Chunk (Split) ──► Embed (Vectors) ──► Qdrant │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│ 2. QUERY PIPELINE (Online / Question Time)                                  │
│ Question ──► Embed Question ──► Search Qdrant ──► Get Context ──► Gemini AI │
│                                                                      │      │
│ Streamlit UI ◄──────────────── Render Answer & Sources ──────────────┘      │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. System Architecture: The 3 Running Servers

To make this app work, you have 3 separate processes communicating together:

```text
  ┌───────────────────────────────────────────────────────────┐
  │ 1. Streamlit (Frontend Web UI)                            │
  │    Runs on http://localhost:8501                          │
  │    - Lets user upload PDF and ask questions               │
  │    - Fires events to Inngest and polls for the results    │
  └─────────────────────────────┬─────────────────────────────┘
                                │ Sends Event / Polls
                                ▼
  ┌───────────────────────────────────────────────────────────┐
  │ 2. Inngest Dev Server (Workflow Engine)                   │
  │    Runs on http://localhost:8288                          │
  │    - Manages task queues, retries, and step execution     │
  │    - Dispatches work to FastAPI worker                    │
  └─────────────────────────────┬─────────────────────────────┘
                                │ Calls registered steps
                                ▼
  ┌───────────────────────────────────────────────────────────┐
  │ 3. FastAPI (Backend Worker)                               │
  │    Runs on http://localhost:8000                          │
  │    - Executes the actual Python functions step-by-step    │
  │    - Communicates with Qdrant Vector DB & Google Gemini   │
  └───────────────────────────────────────────────────────────┘
```

* **Why use Inngest instead of running everything in Streamlit directly?**
  * Processing a 50-page PDF can take 1-2 minutes.
  * If done directly in Streamlit, your web browser freezes or times out.
  * Inngest executes heavy jobs in the background safely with automatic retries if an API fails.

---

## 3. The Codebase Map: How Files Are Connected

Here is how all 5 source files communicate with each other:

```text
                  ┌──────────────────────┐
                  │   custom_types.py    │ ◄─── Pydantic data blueprints
                  └──────────┬───────────┘      (Contract used by all files)
                             │
            ┌────────────────┼────────────────┐
            ▼                                 ▼
   ┌─────────────────┐               ┌─────────────────┐
   │ data_loader.py  │               │  vector_db.py   │
   │ - Reads PDF     │               │ - Manages       │
   │ - Splits chunks │               │   Qdrant DB     │
   │ - Calls Gemini  │               │ - Upserts &     │
   │   for vectors   │               │   searches      │
   └────────┬────────┘               └────────┬────────┘
            │                                 │
            └────────────────┬────────────────┘
                             │ Used by
                             ▼
                     ┌───────────────┐
                     │    main.py    │ ◄─── Backend Orchestrator
                     │ - FastAPI     │      (Glues data_loader + vector_db
                     │ - Inngest     │       together into durable steps)
                     └───────▲───────┘
                             │ Triggers background jobs & returns results
                             │
                     ┌───────┴───────┐
                     │streamli_app.py│ ◄─── Frontend User Interface
                     │ - Streamlit   │      (User uploads PDF & asks queries)
                     └───────────────┘
```

### Why Separate into 5 Files?
* [custom_types.py](file:///f:/Learn/src/learn/custom_types.py): Only data schemas. No database or AI code.
* [data_loader.py](file:///f:/Learn/src/learn/data_loader.py): Only file parsing and embedding math. Knows nothing about APIs or databases.
* [vector_db.py](file:///f:/Learn/src/learn/vector_db.py): Only Qdrant database queries. Knows nothing about PDFs.
* [main.py](file:///f:/Learn/src/learn/main.py): The manager. Wires the above 3 files into Inngest workflows and exposes FastAPI.
* [streamli_app.py](file:///f:/Learn/src/learn/streamli_app.py): The visual screen. Knows how to render buttons, file pickers, and polling.

---

## 4. Deep Dive: File-by-File Breakdown

---

### File 1: [custom_types.py](file:///f:/Learn/src/learn/custom_types.py) — The Data Blueprints

#### What is this file for?
* Defines strict schemas (contracts) for the data passed between functions.
* Uses **Pydantic** to validate that fields exist and are of the right type.

> 💡 **Pydantic (One-Liner)**: A Python library that enforces data types and automatically catches missing or incorrect values.

#### Code & Explanation:

```python
import pydantic 

class RAGChunkAndSrc(pydantic.BaseModel):
    chunks: list[str]
    source_id: str | None = None
```
* **Role**: Output of the PDF chunking step.
* `chunks`: A list of strings containing the chopped-up paragraphs from the PDF.
* `source_id`: Name of the file or PDF path (e.g., `"invoice.pdf"`). `str | None = None` means optional.

```python
class RAGUpsertResult(pydantic.BaseModel):
    ingested: int
```
* **Role**: Output of the database upload step.
* `ingested`: An integer count of how many vectors were saved to Qdrant (e.g., `14`).

```python
class RAGSearchResult(pydantic.BaseModel):
    context: list[str]
    source: list[str]
```
* **Role**: Output of searching Qdrant with a user question.
* `context`: The text paragraphs retrieved from Qdrant that closely match the question.
* `source`: The names of the PDF files where those paragraphs came from.

```python
class RAGQueryResult(pydantic.BaseModel):
    answer: str
    sources: list[str]
    num_context: int
```
* **Role**: The final structured response returned to the user.
* `answer`: The text generated by Gemini.
* `sources`: Citation list of documents referenced.
* `num_context`: How many text chunks were sent to Gemini to produce the answer.

---

### File 2: [data_loader.py](file:///f:/Learn/src/learn/data_loader.py) — The PDF & Embedding Factory

#### What is this file for?
1. Reads PDF files and cuts them into smaller text chunks.
2. Converts raw text strings into lists of numbers (called **embeddings**).

> 💡 **Embedding (One-Liner)**: A list of numbers representing the underlying meaning and concepts of a piece of text.  
> 💡 **Vector (One-Liner)**: An array of decimal numbers used as coordinates in multi-dimensional space.

#### Global Setup & Constants:
```python
load_dotenv()
client = genai.Client()
EMBED_MODEL = "gemini-embedding-001"
EMBED_DIM = 3072
splitter = SentenceSplitter(chunk_size=1000, chunk_overlap=200)
```
* `load_dotenv()`: Reads `GEMINI_API_KEY` from your local `.env` file into system memory.
* `genai.Client()`: Google's official Gemini API client.
* `EMBED_MODEL`: Google's model designed specifically to convert text into embeddings.
* `EMBED_DIM = 3072`: The size of the output coordinate list (3,072 numbers per text chunk).
* `chunk_size=1000`: Target ~1,000 characters per text chunk.
* `chunk_overlap=200`: Each chunk duplicates the last 200 characters of the previous chunk.
  * **Why overlap?** To prevent cutting a crucial sentence in half. Overlap ensures continuous context across slice boundaries.

#### Function 1: `load_and_chunk_pdf(path: str)`
```python
def load_and_chunk_pdf(path: str):
    docs = PDFReader().load_data(file=Path(path))
    texts = [d.text for d in docs if getattr(d, "text", None)]
    chunks = []
    for t in texts:
        chunks.extend(splitter.split_text(t))
    return chunks
```
* **What happens step-by-step**:
  1. `PDFReader().load_data()`: Opens the PDF file and extracts text page by page.
  2. `[d.text for d in docs if getattr(d, "text", None)]`: Filters out empty pages or image-only pages.
  3. `splitter.split_text(t)`: Cuts the page text into ~1000 character chunks respecting sentence boundaries.
  4. `chunks.extend(...)`: Gathers all chunks into a single list of strings and returns it.

#### Function 2: `embedd_text(text: list[str]) -> list[list[float]]`
```python
def embedd_text(text: list[str]) -> list[list[float]]:
    response = client.models.embed_content(
        model=EMBED_MODEL,
        contents=text,
        config=EmbedContentConfig(
            task_type="RETRIEVAL_DOCUMENT",
            output_dimensionality=EMBED_DIM,
        ),
    )
    if response.embeddings is None:
        raise ValueError("Gemini returned no embeddings")

    embeddings = []
    for item in response.embeddings:
        if item.values is None:
            raise ValueError("Gemini returned an empty embedding for one input")
        embeddings.append(item.values)
    return embeddings
```
* **What happens step-by-step**:
  1. Calls Google Gemini `embed_content` API.
  2. `task_type="RETRIEVAL_DOCUMENT"`: Tells Gemini that these texts will be indexed in a database for searching later.
  3. Safety checks: If Gemini fails or returns empty data, it raises a clear `ValueError`.
  4. Extracts `item.values` for each chunk, returning a list of 3,072-number floats (e.g., `[[0.012, -0.045, ...], [...]]`).

---

### File 3: [vector_db.py](file:///f:/Learn/src/learn/vector_db.py) — The Semantic Memory

#### What is this file for?
* Manages **Qdrant**, the vector database.
* Stores chunks and their 3,072-dimensional vectors.
* Performs **similarity searches** when a user asks a question.

> 💡 **Vector Database (One-Liner)**: A database optimized for storing vectors and finding which ones have the most similar coordinates.  
> 💡 **Cosine Distance (One-Liner)**: A mathematical measure of the angle between two vectors (closer angle = closer meaning).  
> 💡 **Upsert (One-Liner)**: "Update + Insert" — updates an item if its ID already exists, or inserts it if it's new.

#### Class: `QdrantStorage`

#### 1. Constructor: `__init__`
```python
class QdrantStorage:
    def __init__(self, url: str = "http://localhost:6333", collection="docs", dim=3072):
        self.client = QdrantClient(url=url, timeout=30)
        self.collection = collection
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(size=dim, distance=Distance.COSINE)
            )
```
* Connects to Qdrant at `http://localhost:6333`.
* `self.collection = "docs"`: The name of the table/container inside Qdrant.
* Checks if `"docs"` exists; if not, creates it with 3,072 dimensions and `Distance.COSINE`.

#### 2. Method: `upsert(ids, vectors, payloads)`
```python
def upsert(self, ids, vectors, payloads):
    points = [PointStruct(id=ids[i], vector=vectors[i], payload=payloads[i]) for i in range(len(ids))]
    self.client.upsert(self.collection, points=points)
```
* **What is a `PointStruct`?** A single row in Qdrant consisting of:
  * `id`: Unique identifier for the chunk.
  * `vector`: The 3,072 float coordinates.
  * `payload`: Extra metadata (the original plain text and the source file name).
* `self.client.upsert(...)`: Saves all points into the collection.

#### 3. Method: `search(query_vector, top_k: int = 5)`
```python
def search(self, query_vector, top_k: int = 5):
    results = self.client.query_points(
        collection_name=self.collection,
        query=query_vector,
        limit=top_k
    ).points

    contexts = []
    sources = set()

    for r in results:
        payload = getattr(r, "payload", None) or {}
        text = payload.get("text", "")
        source = payload.get("source", "")
        if text:
            contexts.append(text)
            sources.add(source)

    return {"contexts": contexts, "sources": sources}
```
* **What happens step-by-step**:
  1. `query_points(...)`: Compares `query_vector` with all stored vectors using Cosine similarity.
  2. `top_k=5`: Grabs the top 5 most similar chunks.
  3. Notice the `.points` accessor: In newer Qdrant client versions (v1.10+), `query_points` returns an object with a `.points` list (fixing earlier errors with deprecated `.search`).
  4. Loops through the results, extracting the matching text and unique source names.
  5. Returns a dictionary: `{"contexts": [...], "sources": {...}}`.

---

### File 4: [main.py](file:///f:/Learn/src/learn/main.py) — The Durable Brain & Orchestrator

#### What is this file for?
* The conductor of the entire orchestra.
* Defines the **FastAPI** web server.
* Implements **Inngest durable functions** for both Ingestion and Querying.

> 💡 **Durable Execution (One-Liner)**: A workflow system where code pauses at checkpoints; if a crash occurs, it resumes from the last successful step instead of restarting from scratch.  
> 💡 **Asynchronous / async / await (One-Liner)**: A way to let Python perform long tasks (like API calls) without blocking the entire program from doing other work.

#### Setup & Inngest Client:
```python
load_dotenv()

inngest_client = inngest.Inngest(
    app_id="rag_app",
    logger=logging.getLogger("uvicorn"),
    is_production=False,
    serializer=inngest.PydanticSerializer()
)
```
* `app_id="rag_app"`: Unique name for your application inside Inngest dashboard.
* `serializer=inngest.PydanticSerializer()`: Teaches Inngest how to save and load your Pydantic models between execution steps.

---

#### Inngest Function 1: `rag_agent_pdf` (Ingestion Workflow)
```python
@inngest_client.create_function(
    fn_id="RAG: Ingest app",
    trigger=inngest.TriggerEvent(event="rag/ingest_pdf"),
)
async def rag_agent_pdf(ctx: inngest.Context):
```
* Wakes up whenever an event named `"rag/ingest_pdf"` arrives.

##### Inside Step 1: `_load`
```python
def _load(ctx: inngest.Context) -> RAGChunkAndSrc:
    pdf_path = ctx.event.data["pdf_path"]
    source_id = ctx.event.data.get("source_id", pdf_path)
    chunks = load_and_chunk_pdf(pdf_path)
    return RAGChunkAndSrc(chunks=chunks, source_id=source_id)
```
* Reads the PDF path from the event payload.
* Calls `load_and_chunk_pdf` from `data_loader.py`.
* Returns `RAGChunkAndSrc`.

##### Inside Step 2: `_upsert`
```python
def _upsert(chunks_and_src: RAGChunkAndSrc) -> RAGUpsertResult:
    chunks = chunks_and_src.chunks
    source_id = chunks_and_src.source_id
    vecs = embedd_text(chunks)
    ids = [str(uuid.uuid5(uuid.NAMESPACE_URL, name=f"{source_id}: {i}")) for i in range(len(chunks))]
    payloads = [{"source": source_id, "text": chunks[i]} for i in range(len(chunks))]
    QdrantStorage().upsert(ids, vecs, payloads)
    return RAGUpsertResult(ingested=len(chunks))
```
* Embeds all chunks using `embedd_text`.
* **Why `uuid.uuid5`?**
  * `uuid5` generates a **deterministic** ID based on the file name and index (e.g., `"report.pdf: 0"`).
  * If you re-upload the same PDF, it generates the exact same IDs and overwrites the old vectors instead of creating messy duplicates!
* Uploads everything into Qdrant.

##### Step Orchestration:
```python
chunks_and_src = await ctx.step.run("load-and-chunk", lambda: _load(ctx), output_type=RAGChunkAndSrc)
ingested = await ctx.step.run("embed-and-upsert", lambda: _upsert(chunks_and_src), output_type=RAGUpsertResult) 
return ingested.model_dump()
```
* `ctx.step.run`: Executes each step as an isolated checkpoint. If step 2 fails, step 1 is never re-run!
* `ingested.model_dump()`: Converts the Pydantic model into a standard Python dictionary for Inngest.

---

#### Inngest Function 2: `rag_query_pdf_ai` (Query & Answer Workflow)
```python
@inngest_client.create_function(
    fn_id="RAG: Query PDF",
    trigger=inngest.TriggerEvent(event="rag/query_pdf_ai")
)
async def rag_query_pdf_ai(ctx: inngest.Context):
```
* Wakes up when user asks a question via event `"rag/query_pdf_ai"`.

##### Step 1: `embed-and-search`
```python
def _search(question: str, top_k: int = 5):
    query_vec = embedd_text([question])[0]
    store = QdrantStorage()
    found = store.search(query_vec, top_k)
    return RAGSearchResult(context=found["contexts"], source=found["sources"])

question = ctx.event.data["question"]
top_k = ctx.event.data.get("top_k", 5)

found = await ctx.step.run("embed-and-search", lambda: _search(question, top_k), output_type=RAGSearchResult)
```
* Converts the question into a 3,072-dimensional vector.
* Queries Qdrant to find the top 5 most relevant paragraphs from the ingested PDFs.

##### Step 2: Prompt Assembly & Gemini Generation
```python
context_block = "\n\n".join(f"- {c}" for c in found.context)
user_content = (
    "Use the following context to answer the question.\n\n"
    f"Context:\n{context_block}\n\n"
    f"Question: {question}\n"
    "Answer concisely using the context above."
)

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY")) 

async def call_gemini():
    response = await client.aio.models.generate_content(
        model="gemini-3.6-flash",
        contents=[
            {"role": "user", "parts": [{"text": user_content}]}
        ], 
        config={
            "max_output_tokens": 1024,
            "temperature": 0.2,
            "system_instruction": "You answer questions using only the provided context."
        }
    )
    return response.text

res = await ctx.step.run("llm-answer", call_gemini)
```
* **Prompt Assembly**: Formats the retrieved text snippets cleanly into a single context block.
* `client.aio.models.generate_content`: Uses Gemini's asynchronous API client (`aio`) for non-blocking performance.
* `model="gemini-3.6-flash"`: Fast, accurate generative AI model.
* `temperature: 0.2`: Keeps randomness low so the model stays strictly factual to the provided PDF text.
* `system_instruction`: Tells the AI to refuse outside knowledge and only use the context.
* Returns:
```python
return {
    "answer": res.strip(), 
    "sources": found.source, 
    "num_contexts": len(found.context)
}
```

##### FastAPI Integration:
```python
app = FastAPI()
inngest.fast_api.serve(app, inngest_client, [rag_agent_pdf, rag_query_pdf_ai])
```
* Exposes your Inngest functions through a FastAPI web route so the Inngest runner can communicate with them.

---

### File 5: [streamli_app.py](file:///f:/Learn/src/learn/streamli_app.py) — The User Interface

#### What is this file for?
* The visual dashboard running in your browser.
* Allows uploading PDF files.
* Allows submitting questions and displays the AI's answer with citations.

> 💡 **Streamlit (One-Liner)**: A Python library that turns scripts into interactive web pages with buttons, inputs, and charts.  
> 💡 **Polling (One-Liner)**: Repeatedly checking an API at intervals (e.g., every 0.5s) until a background task has finished.

#### 1. Page Config & Inngest Client Caching
```python
st.set_page_config(page_title="RAG Ingest PDF", page_icon="📄", layout="centered")

@st.cache_resource
def get_inngest_client() -> inngest.Inngest:
    return inngest.Inngest(app_id="rag_app", is_production=False)
```
* `@st.cache_resource`: Prevents recreating the Inngest client every time the user clicks a button or types a letter. It reuses one global instance.

#### 2. PDF Upload & Triggering Ingestion
```python
def save_uploaded_pdf(file) -> Path:
    uploads_dir = Path("uploads")
    uploads_dir.mkdir(parents=True, exist_ok=True)
    file_path = uploads_dir / file.name
    file_bytes = file.getbuffer()
    file_path.write_bytes(file_bytes)
    return file_path

async def send_rag_ingest_event(pdf_path: Path) -> None:
    client = get_inngest_client()
    await client.send(
        inngest.Event(
            name="rag/ingest_pdf",
            data={
                "pdf_path": str(pdf_path.resolve()),
                "source_id": pdf_path.name,
            },
        )
    )
```
* Saves uploaded files to a local `uploads/` folder.
* Sends the `rag/ingest_pdf` event to Inngest.
* Inngest picks up this event and runs `rag_agent_pdf` in `main.py` in the background.

#### 3. The Polling Logic: How Streamlit gets the Answer
Because `main.py` runs tasks in the background via Inngest, how does Streamlit know when the answer is ready?
Streamlit **polls** the local Inngest API!

```python
def _inngest_api_base() -> str:
    return os.getenv("INNGEST_API_BASE", "http://127.0.0.1:8288/v1")

def fetch_runs(event_id: str) -> list[dict]:
    url = f"{_inngest_api_base()}/events/{event_id}/runs"
    resp = requests.get(url)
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
            raise TimeoutError(f"Timed out waiting for run output")
        time.sleep(poll_interval_s)
```
* `send_rag_query_event`: Sends event `"rag/query_pdf_ai"` and receives a unique `event_id`.
* `wait_for_run_output`: A loop that asks Inngest every `0.5` seconds: *"Is event_id finished yet?"*
* Once `status == "Completed"`, it extracts the generated `answer` and `sources`.

#### 4. The Form & Displaying Results
```python
with st.form("rag_query_form"):
    question = st.text_input("Your question")
    top_k = st.number_input("How many chunks to retrieve", min_value=1, max_value=20, value=5, step=1)
    submitted = st.form_submit_button("Ask")

    if submitted and question.strip():
        with st.spinner("Sending event and generating answer..."):
            event_id = asyncio.run(send_rag_query_event(question.strip(), int(top_k)))
            output = wait_for_run_output(event_id)
            answer = output.get("answer", "")
            sources = output.get("sources", [])

        st.subheader("Answer")
        st.write(answer or "(No answer)")
        if sources:
            st.caption("Sources")
            for s in sources:
                st.write(f"- {s}")
```
* `st.form`: Batches the input so the app only submits when the user presses the **"Ask"** button.
* `st.spinner`: Shows a friendly loading spinner while waiting for Inngest and Gemini.
* Renders the answer and source citations cleanly.

---

## 5. The "Jargon Decoder": Tech Words in One Line

| Term | One-Liner Definition |
| :--- | :--- |
| **RAG** | Retrieval-Augmented Generation: Giving an AI private reference notes before asking it to answer. |
| **Chunking** | Slicing large text into smaller, manageable paragraphs. |
| **Chunk Overlap** | Duplicating boundary words between slices so sentences aren't split in half. |
| **Vector** | An array of decimal numbers representing a position in multi-dimensional space. |
| **Embedding** | Converting words or sentences into vectors that capture their semantic meaning. |
| **Dimensionality (3072)** | The number of coordinates used to represent the meaning of a text slice in Google's model. |
| **Vector Database** | A specialized database designed to store vectors and search for nearest neighbors. |
| **Qdrant** | A high-performance, open-source vector search engine. |
| **Cosine Distance** | A formula measuring the directional angle between two vectors to see how related they are. |
| **Upsert** | An operation that inserts a record if new, or updates it if it already exists. |
| **Payload** | The original text and metadata attached to a vector inside Qdrant. |
| **Top-K** | The number of most-relevant matching results to retrieve (e.g., top 5). |
| **UUID / UUID5** | Universally Unique Identifier: UUID5 is deterministic, producing identical IDs from the same text name. |
| **Pydantic** | A Python data validation library that enforces correct types and fields. |
| **Durable Execution** | A workflow paradigm where steps are saved as checkpoints, allowing recovery after failures. |
| **Inngest** | An event-driven background job platform that handles retries, queues, and multi-step tasks. |
| **FastAPI** | A high-speed, modern Python web framework used for building APIs. |
| **Streamlit** | A rapid Python framework for building interactive web frontends without writing HTML/JS. |
| **Async / Await** | Python keywords allowing code to pause for slow tasks (like network I/O) without freezing the app. |
| **Polling** | Checking an API on a repeating timer to see if a long-running background task has completed. |
| **Temperature** | A setting controlling LLM creativity: lower (0.2) means strictly factual; higher (0.8) means creative. |
| **System Instruction** | High-priority rules given to an LLM guiding its persona, tone, and constraints. |
| **Hallucination** | When an LLM confidently produces false or made-up information. |

---

## 6. How to Run the Entire Project

Open **3 separate terminals** in your project directory:

### Terminal 1: Inngest Dev Server (Task Manager)
```bash
npx inngest-cli@latest dev
```
* Opens the Inngest management dashboard at `http://localhost:8288`.

### Terminal 2: FastAPI Backend (Worker)
```bash
uv run uvicorn learn.main:app --reload --port 8000
```
* Starts the backend server that listens for Inngest function executions.

### Terminal 3: Streamlit Frontend (Web UI)
```bash
uv run streamlit run src/learn/streamli_app.py
```
* Opens your browser at `http://localhost:8501`.
* Upload a PDF, ask any question, and watch the entire pipeline run!
