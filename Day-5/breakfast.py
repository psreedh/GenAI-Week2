from dotenv import load_dotenv
import streamlit as st
from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_openai import ChatOpenAI

load_dotenv()

st.set_page_config(page_title="AI Chef", page_icon="🍳")
st.title("🍳 AI Chef (LangChain + Streamlit)")

# 1. Persist the session store across Streamlit reruns
if "store" not in st.session_state:
    st.session_state.store = {}

# 2. Sidebar controls (session switching + clear history)
with st.sidebar:
    session_id = st.text_input("Session ID", value="user_1")
    if st.button("Clear chat history"):
        st.session_state.store.pop(session_id, None)
        st.rerun()

def get_session_history(sid: str) -> InMemoryChatMessageHistory:
    if sid not in st.session_state.store:
        st.session_state.store[sid] = InMemoryChatMessageHistory()
    return st.session_state.store[sid]

# 3. Build the chain (reuses your existing LCEL + history setup)
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.7)

prompt_template = ChatPromptTemplate.from_messages([
    (
        "system",
        "You are an expert chef. Create a quick 3-step recipe using the ingredients "
        "provided by the user, or answer follow-up tweaks using the conversation history.",
    ),
    MessagesPlaceholder(variable_name="history"),
    ("user", "{ingredients}"),
])

base_chain = prompt_template | llm | StrOutputParser()

chain_with_history = RunnableWithMessageHistory(
    base_chain,
    get_session_history,
    input_messages_key="ingredients",
    history_messages_key="history",
)

history = get_session_history(session_id)

# 4. Render existing messages from history
for msg in history.messages:
    role = "user" if msg.type == "human" else "assistant"
    with st.chat_message(role):
        st.markdown(msg.content)

# 5. Chat input (replaces CLI input() + while True loop)
ingredients = st.chat_input("Enter ingredients (e.g., egg, tomato) or a follow-up...")

if ingredients:
    with st.chat_message("user"):
        st.markdown(ingredients)

    config = {"configurable": {"session_id": session_id}}

    with st.chat_message("assistant"):
        reply = st.write_stream(
            chain_with_history.stream({"ingredients": ingredients}, config=config)
        )

    st.caption(f"Stored messages in '{session_id}': {len(history.messages)}")