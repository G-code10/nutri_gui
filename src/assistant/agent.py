"""Agent de l'assistant NutriScope : le modèle choisit lui-même l'outil à appeler pour chaque question.

Chaque échange est noté dans un journal JSONL et tracé dans MLflow, pour suivre outils, latence et tokens.
Discussion en console, avec Ollama et la base Chroma prêts : python -m src.assistant.agent
"""

import json
import os
import time
from datetime import datetime

import mlflow
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver

from src import config
from src.assistant.tools import make_tools
from src.rag.search import open_cards_index, open_docs_index
from src.utils import require_input

OLLAMA_URL = os.getenv("OLLAMA_URL") or "http://localhost:11434"
CHAT_MODEL = "qwen3:8b"
RECURSION_LIMIT = 10   # nombre maximal d'étapes par question : arrête un agent qui tourne en boucle
MLFLOW_URL = os.getenv("MLFLOW_TRACKING_URI") or "http://localhost:5000"
LOG_PATH = config.DATA_DIR / "assistant_log.jsonl"

SYSTEM_PROMPT = """Tu es l'assistant NutriScope. Tu réponds en français, en quelques phrases, sur les produits alimentaires et la nutrition.

Tu refuses poliment les conseils médicaux et les questions hors alimentation.

Règles sur les produits :
- Dès qu'un produit est nommé, appelle search_product avant de répondre, même s'il a déjà été cherché dans la conversation.
- Si search_product rend "ambigu", ta réponse contient seulement la liste des produits trouvés, le total, et la question : lequel voulez-vous ? Rien d'autre.
- Cite les valeurs d'un seul produit à la fois, telles que l'outil les rend. Ne fais ni moyenne, ni fourchette.
- Une valeur à None est inconnue : dis "non renseigné", ne l'invente pas.
- Pour expliquer un score, appuie-toi seulement sur les valeurs du produit et sur rag_search_docs.
- Pour donner un conseil nutritionnel, appelle d'abord rag_search_docs et cite la source rendue. Sans source, ne donne pas de conseil.

Règles sur la substitution :
- Pour une demande de substitution, appelle suggest_substitutes, jamais rag_search_products.
- S'il rend "non disponible", dis que la substitution n'est pas encore disponible. Ne cite aucun produit de remplacement.

Règles sur la recherche :
- Pour une question générale de nutrition, utilise rag_search_docs et cite la source.
- Si les fiches de rag_search_products ne correspondent pas à la demande, dis que tu n'as pas trouvé de produit adapté.

N'utilise que les données rendues par les outils. Ne donne jamais un chiffre ou une affirmation qui n'y figure pas."""


def make_agent(tools: list):
    """Crée l'agent sans contacter Ollama : le modèle n'est appelé qu'à la première question."""
    model = ChatOpenAI(
        base_url=f"{OLLAMA_URL}/v1",   # point d'accès au format OpenAI d'Ollama
        api_key="ollama",              # obligatoire pour le format OpenAI, ignorée par Ollama
        model=CHAT_MODEL,
        temperature=0,
    )
    return create_agent(
        model,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=InMemorySaver(),   # garde l'historique de chaque thread_id, perdu à l'arrêt
    )


def start_tracing() -> None:
    """Envoie les traces au serveur MLflow du docker-compose, dans la même base que les modèles de ML."""
    os.environ["MLFLOW_ENABLE_ASYNC_TRACE_LOGGING"] = "false"   # trace écrite avant la fin de ask, son id est donc valide
    mlflow.set_tracking_uri(MLFLOW_URL)
    mlflow.set_experiment("nutriscope-assistant")
    mlflow.langchain.autolog()   # chaque appel de l'agent devient une trace


def ask(agent, question: str, thread_id: str) -> dict:
    """Pose une question dans une conversation et note l'échange dans le journal JSONL."""
    agent_config = {"configurable": {"thread_id": thread_id}, "recursion_limit": RECURSION_LIMIT}
    start = time.perf_counter()
    result = agent.invoke({"messages": [HumanMessage(question)]}, agent_config)
    latency_s = time.perf_counter() - start

    # result["messages"] contient tout l'historique du fil : on remonte jusqu'à la question de ce tour
    turn_messages = []
    for message in reversed(result["messages"]):
        if isinstance(message, HumanMessage):
            break
        turn_messages.insert(0, message)

    # Outils appelés et tokens, additionnés sur tous les appels au modèle de ce tour
    tool_calls = []
    input_tokens = 0
    output_tokens = 0
    for message in turn_messages:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                tool_calls.append({"name": call["name"], "args": call["args"]})
            usage = message.usage_metadata or {}
            input_tokens += usage.get("input_tokens", 0)
            output_tokens += usage.get("output_tokens", 0)

    entry = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "thread_id": thread_id,
        "model": CHAT_MODEL,
        "question": question,
        "tool_calls": tool_calls,
        "latency_s": round(latency_s, 2),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "answer": result["messages"][-1].content,
        "mlflow_trace_id": mlflow.get_last_active_trace_id(),   # None si le traçage n'est pas lancé
    }
    with open(LOG_PATH, "a", encoding="utf-8") as log_file:
        log_file.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def main() -> None:
    start_tracing()
    clean_path = require_input(config.CLEAN_DIR, config.CLEAN_PREFIX, ".parquet", None, "python -m nutriscope.pipeline")
    tools = make_tools(clean_path, open_docs_index(), open_cards_index())   # index ouverts une seule fois
    agent = make_agent(tools)
    thread_id = "console-" + datetime.now().strftime("%Y%m%d-%H%M%S")   # une conversation par lancement

    print("Assistant NutriScope, ligne vide pour quitter.")
    while True:
        question = input("> ").strip()
        if not question:
            break
        entry = ask(agent, question, thread_id)
        for call in entry["tool_calls"]:
            print("   outil :", call["name"], call["args"])
        print(entry["answer"])
        print()


if __name__ == "__main__":
    main()
