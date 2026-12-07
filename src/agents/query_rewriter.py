"""Conversation-aware query rewriting with a safe fallback."""
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


def rewrite_followup_query(question, conversation=None):
    turns = (conversation or [])[-4:]
    if not turns:
        return question
    context = "\n".join(
        f"Q: {turn.get('question', '')[:700]}\nA: {turn.get('answer', '')[:900]}"
        for turn in turns
    )
    api_key = os.getenv("GROQ_API_KEY")
    if api_key:
        try:
            client = OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")
            response = client.chat.completions.create(
                model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
                messages=[
                    {"role": "system", "content": (
                        "Rewrite the follow-up as one concise standalone retrieval query. "
                        "Resolve pronouns from context, preserve technical terms and intent. "
                        "Do not answer. Return only the query."
                    )},
                    {"role": "user", "content": f"Conversation:\n{context}\n\nCurrent question:\n{question}"},
                ],
                temperature=0, max_tokens=180,
            )
            rewritten = (response.choices[0].message.content or "").strip()
            if rewritten and len(rewritten) <= 1200:
                return rewritten
        except Exception:
            pass
    previous = " ".join(turn.get("question", "")[:250] for turn in turns)
    return f"{previous} Follow-up question: {question}"[:2000]
