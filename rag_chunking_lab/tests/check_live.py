"""Optional paid-provider smoke check; never imported by unittest discovery."""

from rag_lab.providers import Embeddings, answer

if __name__ == "__main__":
    try:
        vectors = Embeddings("gemini").embed(["Relocation requires director approval.", "Who approves relocation?"])
        print(f"Gemini embeddings returned {len(vectors)} vectors of dimension {len(vectors[0])}")
        text = answer("gemini", "gemini-flash-latest", "Who approves relocation?",
                      "[1] Fictional policy: Relocation requires director approval.")
        print(f"Gemini answer returned: {len(text)} characters; cites supplied source: {'[1]' in text}")
    except Exception as exc:
        # No raw SDK messages or request URLs (which can include credentials).
        print(f"Live check failed: {type(exc).__name__}; status={getattr(exc, 'code', 'n/a')}; category={getattr(exc, 'status', 'n/a')}")
        raise SystemExit(1)
