import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv
import streamlit as st
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)
load_dotenv(override=False)

st.set_page_config(page_title="Multi-PDF RAG", layout="wide")
st.title("Multi-PDF RAG (Multi-File Input & Output)")

if not os.environ.get("OPENAI_API_KEY", "").strip():
    st.error("OPENAI_API_KEY is missing. Add it to your .env file and restart.")
    st.stop()

if "file_stores" not in st.session_state:
    st.session_state.file_stores = {}   # {file_name: InMemoryVectorStore}
    st.session_state.file_chunks = {}   # {file_name: int}
    st.session_state.indexed_keys = set()  # {(name, size)}
    st.session_state.uploader_seed = 0

top_cols = st.columns([5, 1])
with top_cols[1]:
    if st.button("Clear All"):
        st.session_state.file_stores = {}
        st.session_state.file_chunks = {}
        st.session_state.indexed_keys = set()
        st.session_state.uploader_seed += 1
        st.rerun()

uploaded_files = st.file_uploader(
    "Select PDF files (3+ at once or in batches)",
    type="pdf",
    accept_multiple_files=True,
    key=f"pdf_uploader_{st.session_state.uploader_seed}",
)

if uploaded_files:
    new_files = [
        f for f in uploaded_files if (f.name, f.size) not in st.session_state.indexed_keys
    ]

    if new_files:
        embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
        splitter = RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=150)

        with st.spinner(f"Indexing {len(new_files)} new PDF(s)..."):
            with tempfile.TemporaryDirectory() as tmp_dir:
                tmp_path = Path(tmp_dir)
                for f in new_files:
                    pdf_path = tmp_path / f.name
                    pdf_path.write_bytes(f.getvalue())

                    pages = PyPDFLoader(str(pdf_path)).load()
                    for doc in pages:
                        doc.metadata["file_name"] = f.name
                        page = doc.metadata.get("page", 0)
                        doc.metadata["page_num"] = page + 1 if isinstance(page, int) else page

                    chunks = splitter.split_documents(pages)
                    if not chunks:
                        st.warning(f"Skipped {f.name}: no extractable text found.")
                        continue

                    store = InMemoryVectorStore.from_documents(chunks, embedding=embeddings)
                    st.session_state.file_stores[f.name] = store
                    st.session_state.file_chunks[f.name] = len(chunks)
                    st.session_state.indexed_keys.add((f.name, f.size))

if st.session_state.file_stores:
    total_chunks = sum(st.session_state.file_chunks.values())
    summary = ", ".join(
        f"{name} ({count} chunks)" for name, count in st.session_state.file_chunks.items()
    )
    st.caption(f"Indexed files ({len(st.session_state.file_stores)}): {summary}")
    st.success(f"Total indexed chunks: {total_chunks}")

per_file_k = st.slider("Chunks to retrieve per file", min_value=1, max_value=5, value=2)

with st.form("qa_form", clear_on_submit=False):
    question = st.text_input("Ask a question across all uploaded PDFs")
    submitted = st.form_submit_button("Ask All Files")

def format_docs(docs):
    blocks = []
    sources = []
    seen = set()
    for i, d in enumerate(docs, start=1):
        name = d.metadata.get("file_name", Path(d.metadata.get("source", "unknown")).name)
        page_num = d.metadata.get("page_num", d.metadata.get("page", "?"))
        blocks.append(f"[{i}] ({name}, page {page_num})\n{d.page_content}")
        label = f"{name} page {page_num}"
        if label not in seen:
            seen.add(label)
            sources.append(label)
    return "\n\n".join(blocks), sources

if submitted and question.strip():
    if not st.session_state.file_stores:
        st.warning("Upload and index at least one PDF first.")
    else:
        q = question.strip()
        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

        per_file_prompt = ChatPromptTemplate.from_template(
            """Answer ONLY from this file's context.
If the answer is not in this file, say "Not mentioned in this file."
Include inline citations like [1], [2].

Context:
{context}

Question:
{question}"""
        )

        combined_prompt = ChatPromptTemplate.from_template(
            """Synthesize a single answer using ONLY the per-file outputs below.
- Explicitly note where files agree or disagree (never silently pick one).
- Cite the file names when referencing facts.

Per-file outputs:
{per_file_outputs}

Question:
{question}"""
        )

        per_file_results = {}
        all_sources = []

        with st.spinner("Retrieving and answering from every uploaded PDF..."):
            for file_name, store in st.session_state.file_stores.items():
                docs = store.as_retriever(search_kwargs={"k": per_file_k}).invoke(q)
                context_str, sources = format_docs(docs)
                all_sources.extend(sources)

                file_answer = (per_file_prompt | llm).invoke(
                    {"context": context_str, "question": q}
                ).content
                per_file_results[file_name] = {
                    "answer": file_answer,
                    "sources": sources,
                    "context": context_str,
                }

            combined_input = "\n\n".join(
                f"=== {fname} ===\n{data['answer']}\nSources: {', '.join(data['sources'])}"
                for fname, data in per_file_results.items()
            )
            combined_answer = (combined_prompt | llm).invoke(
                {"per_file_outputs": combined_input, "question": q}
            ).content

        st.markdown("### Combined Answer (All Files)")
        st.write(combined_answer)
        if all_sources:
            st.caption("Sources: " + " | ".join(dict.fromkeys(all_sources)))

        st.markdown("### Output by File")
        tabs = st.tabs(list(per_file_results.keys()))
        for tab, (fname, data) in zip(tabs, per_file_results.items()):
            with tab:
                st.write(data["answer"])
                if data["sources"]:
                    st.caption("Sources: " + " | ".join(data["sources"]))
                with st.expander("Retrieved chunks"):
                    st.text(data["context"])

