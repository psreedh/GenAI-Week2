import os
import re
from collections import deque
from pathlib import Path
from urllib.parse import urljoin, urlparse

from dotenv import load_dotenv
import requests
import streamlit as st
from bs4 import BeautifulSoup
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)
load_dotenv(override=False)

st.set_page_config(page_title="Multi-URL Topic RAG", layout="wide")
st.title("Multi-URL RAG (Topic Link Crawler & Consolidated Answers)")

if not os.environ.get("OPENAI_API_KEY", "").strip():
    st.error("OPENAI_API_KEY is missing. Add it to your .env file and restart.")
    st.stop()

if "url_stores" not in st.session_state:
    st.session_state.url_stores = {}     # {url: InMemoryVectorStore}
    st.session_state.url_chunks = {}     # {url: int}
    st.session_state.url_titles = {}     # {url: str}
    st.session_state.url_seeds = {}      # {url: seed_url}
    st.session_state.url_errors = {}     # {url: str}
    st.session_state.indexed_urls = set()

SKIP_EXTS = (
    ".pdf", ".zip", ".tar", ".gz", ".jpg", ".jpeg", ".png", ".gif",
    ".svg", ".webp", ".mp4", ".mp3", ".css", ".js", ".xml", ".json",
)

HEADERS = {"User-Agent": "Mozilla/5.0 (Multi-URL-Topic-RAG)"}


def parse_urls(raw_text: str) -> list[str]:
    parts = [u.strip() for u in re.split(r"[,\n]+", raw_text)]
    cleaned, seen = [], set()
    for u in parts:
        if not u:
            continue
        if not u.startswith(("http://", "https://")):
            u = "https://" + u
        parsed = urlparse(u)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            norm = parsed._replace(fragment="").geturl()
            if norm not in seen:
                seen.add(norm)
                cleaned.append(norm)
    return cleaned


def extract_keywords(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z0-9_-]{3,}", text.lower())
    stop = {"http", "https", "www", "html", "about", "docs", "page", "with", "from", "that", "this"}
    return [t for t in dict.fromkeys(tokens) if t not in stop]


def fetch_page(url: str, timeout: int = 12) -> tuple[str, str, list[tuple[str, str]]]:
    resp = requests.get(url, headers=HEADERS, timeout=timeout)
    resp.raise_for_status()
    content_type = resp.headers.get("Content-Type", "").lower()
    if "text/html" not in content_type and "xhtml" not in content_type:
        raise ValueError(f"Unsupported content type: {content_type or 'unknown'}")

    soup = BeautifulSoup(resp.text, "html.parser")
    title = (soup.title.string or "").strip() if soup.title and soup.title.string else url

    links: list[tuple[str, str]] = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        abs_url = urljoin(url, href)
        parsed = urlparse(abs_url)
        if parsed.scheme not in ("http", "https"):
            continue
        clean_url = parsed._replace(fragment="").geturl()
        if clean_url.lower().endswith(SKIP_EXTS):
            continue
        anchor = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
        links.append((clean_url, anchor))

    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
    return title, text, links


def rank_relevant_links(
    seed_url: str,
    current_url: str,
    links: list[tuple[str, str]],
    keywords: list[str],
    same_section_only: bool,
) -> list[str]:
    seed_parsed = urlparse(seed_url)
    seed_prefix = "/".join(seed_parsed.path.rstrip("/").split("/")[:-1])

    scored: list[tuple[int, str]] = []
    seen = {seed_url, current_url}

    for candidate, anchor in links:
        if candidate in seen:
            continue
        seen.add(candidate)

        c_parsed = urlparse(candidate)
        if c_parsed.netloc != seed_parsed.netloc:
            continue

        score = 0
        if same_section_only and seed_prefix and c_parsed.path.startswith(seed_prefix):
            score += 3

        haystack = f"{candidate.lower()} {anchor.lower()}"
        for kw in keywords:
            if kw in haystack:
                score += 2

        if same_section_only and score < 3 and keywords and not any(kw in haystack for kw in keywords):
            continue

        scored.append((score, candidate))

    scored.sort(key=lambda item: (-item[0], item[1]))
    return [u for _, u in scored]


top_cols = st.columns([5, 1])
with top_cols[1]:
    if st.button("Clear All"):
        st.session_state.url_stores = {}
        st.session_state.url_chunks = {}
        st.session_state.url_titles = {}
        st.session_state.url_seeds = {}
        st.session_state.url_errors = {}
        st.session_state.indexed_urls = set()
        st.rerun()

with st.form("url_index_form", clear_on_submit=False):
    raw_urls = st.text_area(
        "Enter URLs (comma-separated)",
        placeholder="https://techdocs.zebra.com/zds/about/, https://example.com/docs",
        height=85,
    )
    topic_keywords = st.text_input(
        "Topic keywords for filtering linked pages (optional; defaults to URL path words)",
        placeholder="zds, design system, components, accessibility",
    )
    c1, c2, c3 = st.columns(3)
    with c1:
        max_depth = st.selectbox("Link crawl depth", options=[0, 1, 2], index=1)
    with c2:
        max_pages_per_seed = st.slider("Max linked pages per URL", min_value=1, max_value=20, value=6)
    with c3:
        same_section_only = st.checkbox("Stay in same URL section/domain", value=True)

    index_submitted = st.form_submit_button("Crawl & Index Topic Links")

if index_submitted:
    seed_urls = parse_urls(raw_urls)
    if not seed_urls:
        st.warning("Enter at least one valid URL.")
    else:
        embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
        splitter = RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=150)

        with st.spinner("Discovering topic links and indexing pages..."):
            for seed in seed_urls:
                seed_kw = extract_keywords(f"{topic_keywords} {urlparse(seed).path}")
                queue = deque([(seed, 0)])
                visited_for_seed = set()
                crawled_linked_count = 0

                while queue:
                    current_url, depth = queue.popleft()
                    if current_url in visited_for_seed:
                        continue
                    visited_for_seed.add(current_url)

                    if current_url != seed:
                        if crawled_linked_count >= max_pages_per_seed:
                            continue
                        crawled_linked_count += 1

                    if current_url in st.session_state.indexed_urls:
                        continue

                    try:
                        title, text, links = fetch_page(current_url)
                        if not text:
                            st.session_state.url_errors[current_url] = "No extractable text found."
                            continue

                        doc = Document(
                            page_content=text,
                            metadata={"source_url": current_url, "title": title, "seed_url": seed},
                        )
                        chunks = [c for c in splitter.split_documents([doc]) if c.page_content]
                        if not chunks:
                            st.session_state.url_errors[current_url] = "No chunks produced."
                            continue

                        store = InMemoryVectorStore.from_documents(chunks, embedding=embeddings)
                        st.session_state.url_stores[current_url] = store
                        st.session_state.url_chunks[current_url] = len(chunks)
                        st.session_state.url_titles[current_url] = title
                        st.session_state.url_seeds[current_url] = seed
                        st.session_state.url_errors.pop(current_url, None)
                        st.session_state.indexed_urls.add(current_url)

                        if depth < max_depth:
                            next_links = rank_relevant_links(
                                seed_url=seed,
                                current_url=current_url,
                                links=links,
                                keywords=seed_kw,
                                same_section_only=same_section_only,
                            )
                            remaining = max_pages_per_seed - crawled_linked_count
                            for nxt in next_links[: max(0, remaining)]:
                                if nxt not in visited_for_seed and nxt not in st.session_state.indexed_urls:
                                    queue.append((nxt, depth + 1))
                    except Exception as exc:
                        st.session_state.url_errors[current_url] = str(exc)

if st.session_state.url_stores:
    total_chunks = sum(st.session_state.url_chunks.values())
    st.success(
        f"Indexed {len(st.session_state.url_stores)} page(s) across {total_chunks} total chunks."
    )
    with st.expander("Indexed pages & discovered links"):
        for u, count in st.session_state.url_chunks.items():
            seed = st.session_state.url_seeds.get(u, u)
            role = "Seed" if u == seed else f"Linked from {seed}"
            st.write(f"- **{st.session_state.url_titles.get(u, u)}** (`{u}`) — {count} chunks ({role})")

for bad_url, err in st.session_state.url_errors.items():
    st.warning(f"Failed to index {bad_url}: {err}")

per_url_k = st.slider("Chunks to retrieve per indexed page", min_value=1, max_value=5, value=2)

with st.form("qa_form", clear_on_submit=False):
    question = st.text_input("Ask a question across all crawled topic pages")
    ask_submitted = st.form_submit_button("Search All Indexed Pages")

if ask_submitted and question.strip():
    if not st.session_state.url_stores:
        st.warning("Crawl and index at least one URL first.")
    else:
        q = question.strip()
        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

        per_page_prompt = ChatPromptTemplate.from_template(
            """Answer ONLY from this webpage's context.
If the answer is not on this page, say "Not mentioned on this page."
Include inline citations like [1], [2].

Context:
{context}

Question:
{question}"""
        )

        consolidated_prompt = ChatPromptTemplate.from_template(
            """Provide a consolidated answer using ONLY the per-page findings below.
- Combine matching facts across pages and sub-links.
- If pages disagree or conflict, explicitly call out the disagreement rather than silently picking one.
- Cite the exact URLs for every claim.

Per-page findings:
{per_page_outputs}

Question:
{question}"""
        )

        per_page_results = {}

        with st.spinner("Searching every indexed page and sub-link..."):
            for url, store in st.session_state.url_stores.items():
                docs = store.as_retriever(search_kwargs={"k": 3}).invoke(q)
                context_str = "\n\n".join(
                    f"[{i}] ({url})\n{d.page_content}" for i, d in enumerate(docs, start=1)
                )
                page_answer = (per_page_prompt | llm).invoke(
                    {"context": context_str, "question": q}
                ).content
                per_page_results[url] = {"answer": page_answer, "context": context_str}

            consolidated_input = "\n\n".join(
                f"=== {u} ===\n{data['answer']}" for u, data in per_page_results.items()
            )
            consolidated_answer = (consolidated_prompt | llm).invoke(
                {"per_page_outputs": consolidated_input, "question": q}
            ).content

        st.markdown("### Consolidated Answer")
        st.write(consolidated_answer)
        st.caption("Sources: " + " | ".join(per_page_results.keys()))

        st.markdown("### Findings by Crawled URL")
        labels = [f"{st.session_state.url_titles.get(u, u)[:35]} ({i+1})" for i, u in enumerate(per_page_results)]
        tabs = st.tabs(labels)
        for tab, (url, data) in zip(tabs, per_page_results.items()):
            with tab:
                st.caption(url)
                st.write(data["answer"])
                with st.expander("Retrieved chunks"):
                    st.text(data["context"])