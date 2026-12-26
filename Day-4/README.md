# Multi-PDF & Multi-URL Topic RAG (Streamlit + LangChain)

A two-app **Retrieval-Augmented Generation (RAG)** repository built with **Streamlit**, **LangChain**, and **OpenAI** (`text-embedding-3-small` + `gpt-4o-mini`). Both apps index each source into its own isolated `InMemoryVectorStore`, generate grounded per-source answers with inline citations, and then synthesize a consolidated answer that highlights agreements and conflicts across sources.

## Apps Included

| File | Description |
| :--- | :--- |
| `multi_pdf_rag.py` | Upload 3+ PDFs at once or in batches, index each PDF independently, inspect per-file answers in tabs, and view a combined answer across all files. |
| `multi_url_rag.py` | Enter one or more seed URLs, optionally filter and crawl relevant internal links by keyword and depth, index each page separately, and generate consolidated URL-cited answers. |

*(Rename `multi_pdf_rag.py` and `multi_url_rag.py` in the commands below if your filenames differ.)*

---

## Features

### 1. Multi-PDF RAG (`multi_pdf_rag.py`)
* **Batch & Incremental Uploads**: Upload multiple PDFs at once or add more in batches without re-indexing already processed `(file_name, size)` pairs.
* **Per-File Vector Stores**: Creates a dedicated `InMemoryVectorStore` per PDF with page-number metadata (`page_num`).
* **Configurable Retrieval**: Use the **Chunks to retrieve per file** slider (`1`–`5`, default `2`).
* **Two-Stage Synthesis**: Answers each PDF independently with inline citations (`[1]`, `[2]`), then synthesizes a combined answer flagging agreements and disagreements.
* **Clear All Reset**: Clears all stores, chunk counts, and resets the file uploader state.

### 2. Multi-URL Topic RAG (`multi_url_rag.py`)
* **Topic-Aware Link Crawler**: Performs BFS crawling from comma- or newline-separated seed URLs with configurable **depth** (`0`, `1`, `2`), **max linked pages per seed** (`1`–`20`), and **same section/domain** filtering.
* **Smart Link Ranking**: Scores discovered links using section path prefix matching and keyword matching from optional topic keywords (or URL path tokens).
* **Asset & Content Filtering**: Skips binary/static extensions (`.pdf`, `.zip`, `.png`, `.css`, `.js`, etc.) and strips `<script>`, `<style>`, `<noscript>`, and `<svg>` tags.
* **Per-URL Findings & Consolidated Answer**: Generates grounded per-page answers and a consolidated answer citing exact URLs.
* **Error Tracking**: Displays warnings for any URL that fails to fetch or extract text without stopping the rest of the crawl.

---

## Architecture Flowcharts

### Multi-PDF RAG
```mermaid
flowchart TD
    A[Upload Multiple PDFs] --> B[Save to TemporaryDirectory]
    B --> C[Load Pages via PyPDFLoader]
    C --> D[Split Chunks: 900 chars / 150 overlap]
    D --> E[Embed with text-embedding-3-small]
    E --> F[Store per-file InMemoryVectorStore]
    F --> G[User submits Question]
    G --> H[Retrieve top-k chunks per PDF]
    H --> I[Per-File LLM Answer with Citations]
    I --> J[Synthesis LLM: Combined Answer]
    J --> K[Display Combined Answer + Per-File Tabs]
```

### Multi-URL Topic RAG
```mermaid
flowchart TD
    A[Enter Seed URLs & Topic Keywords] --> B[BFS Crawl Queue up to max_depth]
    B --> C[Fetch HTML & Parse with BeautifulSoup]
    C --> D[Extract Text & Rank Internal Links]
    D --> E[Split Chunks: 900 chars / 150 overlap]
    E --> F[Embed & Store per-URL InMemoryVectorStore]
    F --> G[User submits Question]
    G --> H[Retrieve chunks per indexed URL]
    H --> I[Per-Page LLM Answer with Citations]
    I --> J[Synthesis LLM: Consolidated Answer]
    J --> K[Display Consolidated Answer + Per-URL Tabs]
```

---

## Prerequisites

* **Python** 3.10+
* **OpenAI API Key**

## Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/<your-username>/<your-repo-name>.git
   cd <your-repo-name>
   ```

2. **Create and activate a virtual environment**
   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

## Configuration (`.env`)

Create a `.env` file in the same folder as the scripts (it is loaded from `BASE_DIR / ".env"`):

```env
OPENAI_API_KEY=your_openai_api_key_here
```

## Usage

### Run the Multi-PDF RAG App
```bash
streamlit run multi_pdf_rag.py
```

### Run the Multi-URL Topic RAG App
```bash
streamlit run multi_url_rag.py
```

## Notes

* Both apps store embeddings **in memory** inside `st.session_state`, so refreshing the browser tab or restarting Streamlit clears indexed documents and URLs.
* In `multi_url_rag.py`, the retrieval slider controls `per_url_k` in the UI, while the retriever call currently uses a fixed `search_kwargs={"k": 3}`.
* `pypdf` is included in `requirements.txt` because `PyPDFLoader` relies on it to extract text from PDF files.

## License

This project is open-source and available under the [MIT License](LICENSE).