import requests
from langchain.tools import tool

@tool
def web_search(query: str) -> str:
    """Search the web for current information on a topic.
    Use this when you need up-to-date facts, news, or research."""
    # Using DuckDuckGo Instant Answer API (no key needed for learning)
    url = "https://api.duckduckgo.com/"
    params = {"q": query, "format": "json", "no_html": 1, "skip_disambig": 1}
    resp = requests.get(url, params=params, timeout=10)
    data = resp.json()
    
    result = data.get("AbstractText", "")
    if not result:
        # Fall back to related topics
        topics = data.get("RelatedTopics", [])[:3]
        result = "\n".join(t.get("Text", "") for t in topics if "Text" in t)
    
    return result or "No results found. Try rephrasing your query."

@tool
def calculate(expression: str) -> str:
    """Evaluate a mathematical expression. 
    Input must be a valid Python math expression like '2 ** 10' or '(15 * 4) / 3'."""
    try:
        # Safe eval — only allows math operations
        allowed = {k: v for k, v in __builtins__.items() 
                   if k in ("abs", "round", "min", "max", "sum", "pow")}
        result = eval(expression, {"__builtins__": allowed})
        return str(result)
    except Exception as e:
        return f"Error: {e}"

@tool
def summarise_text(text: str) -> str:
    """Summarise a long piece of text into bullet points.
    Use this after gathering raw search results to condense them."""
    lines = [l.strip() for l in text.split(".") if len(l.strip()) > 40]
    bullets = "\n".join(f"• {l}." for l in lines[:5])
    return bullets or text[:500]