# 🍳 AI Chef (LangChain + Streamlit)

An interactive web-based recipe assistant built with **Streamlit**, **LangChain (LCEL)**, and **OpenAI (`gpt-4o-mini`)**. Enter a list of ingredients to generate a quick 3-step recipe, or ask follow-up questions to tweak the dish using persistent per-session conversation memory.

## Features

* **Interactive Chat UI**: Built with Streamlit's `st.chat_message` and `st.chat_input` for a smooth conversational experience.
* **Real-Time Streaming**: Streams AI responses token-by-token using `st.write_stream` and `chain_with_history.stream(...)`.
* **Session-Based Memory**: Persists chat history across Streamlit reruns via `st.session_state.store` and LangChain's `RunnableWithMessageHistory` + `InMemoryChatMessageHistory`.
* **Sidebar Session Controls**:
  * Switch between independent conversations by changing the **Session ID**.
  * Clear the active session's history with a single click (**Clear chat history**).
* **Follow-Up Context Awareness**: Remembers previous ingredients and recipes so you can ask for substitutions, spice adjustments, or dietary tweaks.

## Flowchart

```mermaid
flowchart TD
    A[User opens Streamlit App] --> B[Initialize st.session_state.store]
    B --> C[Sidebar: Enter Session ID or Clear History]
    C --> D{Clear clicked?}
    D -- Yes --> E[Remove session from store & st.rerun]
    D -- No --> F[Load InMemoryChatMessageHistory for Session ID]
    F --> G[Render Existing Messages in Chat UI]
    G --> H[User enters ingredients / follow-up]
    H --> I[Display user message]
    I --> J[RunnableWithMessageHistory injects history]
    J --> K[ChatPromptTemplate + gpt-4o-mini + StrOutputParser]
    K --> L[Stream reply via st.write_stream]
    L --> M[Save turn to session history & show message count]
    M --> H
```

## How It Works

1. **Prompt & LCEL Chain**:
   * Uses `ChatPromptTemplate` with a system chef persona, a `MessagesPlaceholder` for conversation history, and the user's `{ingredients}` input.
   * Pipes the prompt into `ChatOpenAI(model="gpt-4o-mini", temperature=0.7)` and `StrOutputParser()`.
2. **History Wrapper**:
   * Wraps the base chain in `RunnableWithMessageHistory`, mapping `input_messages_key="ingredients"` and `history_messages_key="history"`.
3. **Streamlit State Management**:
   * Stores each `session_id`'s `InMemoryChatMessageHistory` inside `st.session_state.store` so conversations persist across UI reruns.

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

Create a `.env` file in the root directory (or inside your project folder) and add your OpenAI API key:

```env
OPENAI_API_KEY=your_openai_api_key_here
```

## Usage

Run the Streamlit app:

```bash
streamlit run app.py
```

*(Replace `app.py` with your actual Python filename.)*

### Example Prompts

* *"egg, tomato, onion"*
* *"Make it vegetarian"*
* *"Can you make that spicy and give a side dish idea?"*

## Notes

* Chat history is stored **in memory** inside Streamlit's `session_state`, so refreshing the browser tab or restarting the server will reset all sessions.
* A caption below each response displays the total number of stored messages for the active `Session ID`.

## License

This project is open-source and available under the [MIT License](LICENSE).