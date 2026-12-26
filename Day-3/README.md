# LangChain OpenAI — Batch Prompt Runner

A minimal Python script using **LangChain** and **OpenAI (`gpt-4o-mini`)** to load environment variables before client initialization and sequentially invoke a list of prompts.

## Overview

The script demonstrates:
- Loading environment variables via `load_dotenv()` **before** importing `ChatOpenAI` so API keys and tracing configurations are available at initialization.
- Calling `llm.invoke()` in a loop over a predefined list of prompts.
- Printing each response cleanly with numbered headers.

### Included Prompts
1. Explain what a Python virtual environment is in 2 sentences.
2. Give 3 bullet points on why explicit waits beat `time.sleep` in Playwright.
3. Compare NSE and BSE in 5 short bullet points, including settlement cycles and retail participation trade-offs.

## Prerequisites

- **Python** 3.9+
- **OpenAI API Key**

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

Create a `.env` file in the same directory as the script:

```env
OPENAI_API_KEY=your_openai_api_key_here
```

## Usage

Run the script from your terminal:

```bash
python your_script_name.py
```

*(Replace `your_script_name.py` with your actual filename.)*

### Example Output Format
```text
--- Prompt 1 ---
<response content>

--- Prompt 2 ---
<response content>

--- Prompt 3 ---
<response content>
```

## License

This project is open-source and available under the [MIT License](LICENSE).