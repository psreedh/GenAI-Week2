from dotenv import load_dotenv

# Must run before importing ChatOpenAI so env vars are present during client/tracing init
load_dotenv()

from langchain_openai import ChatOpenAI


def main() -> None:

    
    llm = ChatOpenAI(model="gpt-4o-mini")

    prompts = [
        "Explain what a Python virtual environment is in 2 sentences.",
        "Give 3 bullet points on why explicit waits beat time.sleep in Playwright.",
        "Compare NSE and BSE in 5 short bullet points, including a brief summary of settlement cycles and retail participation trade offs."
    ]

    for index, prompt in enumerate(prompts, start=1):
        response = llm.invoke(prompt)
        print(f"--- Prompt {index} ---")
        print(response.content)
        print()


if __name__ == "__main__":
    main()