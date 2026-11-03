#!/usr/bin/env python3
"""
Modulo condiviso: fonti RSS, filtri, riassunto Gemini, invio CallMeBot.
Contiene le funzioni usate da collect.py e send.py.
"""

import os
import sys
import time
import logging
import feedparser
import requests
from google import genai
from datetime import datetime, timedelta
from urllib.parse import quote
from dotenv import load_dotenv

load_dotenv()

# -------------------------------------------------------------------
# 0. LOGGING
# -------------------------------------------------------------------
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("ai-tools-agent")

# -------------------------------------------------------------------
# 1. CONFIGURAZIONE
# -------------------------------------------------------------------
GEMINI_API_KEY   = os.environ.get("GEMINI_API_KEY", "")
CALLMEBOT_PHONE  = os.environ.get("CALLMEBOT_PHONE", "")
CALLMEBOT_APIKEY = os.environ.get("CALLMEBOT_APIKEY", "")

GEMINI_MODEL = "gemini-3.5-flash-lite"
CALLMEBOT_MAX_LEN = 900

FEED_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; AINewsAgent/1.0)"}

# -------------------------------------------------------------------
# 1a. FONTI RSS ORIENTATE AI TOOL
# -------------------------------------------------------------------
RSS_FEEDS = [
    # Testate generaliste con sezione AI/tool molto attiva
    "https://techcrunch.com/category/artificial-intelligence/feed/",
    "https://venturebeat.com/category/ai/feed/",
    "https://www.theverge.com/ai-artificial-intelligence/rss/index.xml",
    "https://www.artificialintelligence-news.com/feed/",

    # Blog ufficiali dei vendor (nuovi tool e release)
    "https://openai.com/news/rss.xml",
    "https://blog.google/technology/ai/rss/",
    "https://deepmind.google/blog/rss.xml",
    "https://www.anthropic.com/news/rss.xml",
    "https://ai.meta.com/blog/rss/",
    "https://huggingface.co/blog/feed.xml",
    "https://mistral.ai/news/feed.xml",

    # Community e directory di tool AI
    "https://www.producthunt.com/feed?category=artificial-intelligence",
    "https://news.ycombinator.com/rss",
    "https://www.reddit.com/r/artificial/.rss",
    "https://www.reddit.com/r/LocalLLaMA/.rss",
]

# -------------------------------------------------------------------
# 1b. FILTRI
# -------------------------------------------------------------------
TOOL_KEYWORDS = [
    "launch", "launches", "launched", "release", "released", "releases",
    "introduc", "announc", "unveil", "debut", "now available", "rolls out",
    "new tool", "new app", "new feature", "new model", "open source", "open-source",
    "api", "sdk", "plugin", "extension", "beta", "preview", "update",
    "agent", "assistant", "copilot", "chatbot", "workflow", "automation",
    "editor", "generator", "studio", "platform", "app", "tool",
    "benchmark", "demo", "playground",
]

AI_KEYWORDS = [
    "ai", "llm", "gpt", "claude", "gemini", "deepseek", "llama", "mistral",
    "qwen", "transformer", "diffusion", "anthropic", "openai", "chatgpt",
    "machine learning", "deep learning", "neural", "foundation model",
    "embedding", "midjourney", "stable diffusion", "groq", "genai", "generative",
    "agent", "rag", "fine-tun", "multimodal", "vision", "voice", "tts", "asr",
]

EXCLUDE_KEYWORDS = [
    "funding", "raises", "valuation", "ipo", "acquisition", "acquires",
    "lawsuit", "regulation", "regulator", "antitrust", "ban", "policy",
    "stock", "revenue", "earnings", "layoff", "ceo", "hiring",
    "election", "congress", "senate", "parliament", "gdpr", "copyright",
]


def _is_tool_news(title: str, summary: str) -> bool:
    """True se la notizia parla di un nuovo tool AI e non è finanza/regolamentazione."""
    text = f"{title} {summary}".lower()
    if not any(kw in text for kw in AI_KEYWORDS):
        return False
    if not any(kw in text for kw in TOOL_KEYWORDS):
        return False
    if any(kw in text for kw in EXCLUDE_KEYWORDS):
        return False
    return True


# -------------------------------------------------------------------
# 2. RACCOLTA DELLE NOTIZIE
# -------------------------------------------------------------------
def fetch_news(hours=30, max_articles=40):
    """Legge i feed RSS e restituisce solo articoli su nuovi tool AI."""
    cutoff = datetime.now() - timedelta(hours=hours)
    articles = []
    seen_links = set()

    for feed_url in RSS_FEEDS:
        log.debug("Lettura feed: %s", feed_url)
        try:
            feed = feedparser.parse(feed_url, request_headers=FEED_HEADERS)
            log.debug("  → %d entry trovate in %s", len(feed.entries), feed_url)
            for entry in feed.entries:
                published = None
                if hasattr(entry, "published_parsed") and entry.published_parsed:
                    published = datetime.fromtimestamp(
                        time.mktime(entry.published_parsed)
                    )
                if published and published < cutoff:
                    continue

                title = entry.get("title", "")
                summary = entry.get("summary", "")
                if not _is_tool_news(title, summary):
                    continue

                link = entry.get("link", "")
                if not link or link in seen_links:
                    continue
                seen_links.add(link)

                articles.append({
                    "title": title or "Senza titolo",
                    "link": link,
                    "summary": summary[:500],
                    "source": feed.feed.get("title", feed_url),
                })
                log.debug("  + tool: %s", title[:80])

                if len(articles) >= max_articles:
                    break
            if len(articles) >= max_articles:
                break
        except Exception as e:
            log.exception("Errore nel leggere %s: %s", feed_url, e)

    log.info("Totale articoli tool raccolti: %d", len(articles))
    return articles


# -------------------------------------------------------------------
# 3. RIASSUNTO CON GEMINI
# -------------------------------------------------------------------
def summarize_with_gemini(articles):
    """Chiede a Gemini un bollettino dei NUOVI TOOL con 'cosa fanno'."""
    if not articles:
        return "Nessun nuovo tool AI rilevante nelle ultime 24 ore."

    log.info("Chiamata Gemini (%s) con %d articoli...", GEMINI_MODEL, len(articles))
    client = genai.Client(api_key=GEMINI_API_KEY)

    news_text = "\n\n".join(
        f"FONTE: {a['source']}\nTITOLO: {a['title']}\nLINK: {a['link']}\nESTRATTO: {a['summary']}"
        for a in articles
    )

    prompt = f"""Sei un analista esperto di tool di intelligenza artificiale.
Il tuo compito è scrivere un bollettino giornaliero in italiano dedicato ESCLUSIVAMENTE
ai NUOVI TOOL AI e agli aggiornamenti rilevanti di tool esistenti pubblicati nelle ultime 24 ore.

Per OGNI tool menzionato nelle notizie, spiega in modo chiaro e concreto:
1. **Nome del tool** e chi lo produce (azienda/team), se disponibile.
2. **Cosa fa**: descrizione pratica in 1–2 frasi, con un esempio d'uso reale
   (es. "trasforma un PDF in un quiz interattivo", "genera video da un prompt testuale").
3. **A chi serve** (sviluppatori, designer, marketer, ricercatori, uso personale…).
4. **Cosa lo distingue** rispetto a tool simili, se emerge dal testo.
5. **Link** alla fonte originale.

Regole ferree:
- Includi SOLO notizie che presentano un tool nuovo, un nuovo modello utilizzabile
  come tool, o un aggiornamento sostanziale di un tool esistente.
- Escludi: round di finanziamento, acquisizioni, regolamentazione, cause legali,
  dichiarazioni di CEO, analisi di mercato, opinioni. Se una notizia non descrive
  un tool utilizzabile, NON inserirla.
- Non inventare funzionalità non presenti nel testo fornito. Se un dettaglio manca,
  omettilo invece di ipotizzarlo.
- Se non ci sono nuovi tool nelle notizie, rispondi esattamente con:
  "Nessun nuovo tool AI rilevante nelle ultime 24 ore."
- Formato: elenco puntato, un tool per voce, massimo 180 parole totali
  (il messaggio verrà inviato su WhatsApp).

NOTIZIE:
{news_text}
"""

    try:
        interaction = client.interactions.create(
            model=GEMINI_MODEL,
            input=prompt,
        )
        text = interaction.output_text
        log.info("Riassunto Gemini ricevuto: %d caratteri", len(text))
        return text
    except Exception as e:
        log.exception("Errore Gemini: %s", e)
        return f"Errore durante la generazione del riassunto: {e}"


# -------------------------------------------------------------------
# 4. INVIO SU WHATSAPP CON CALLMEBOT
# -------------------------------------------------------------------
CALLMEBOT_ERROR_MARKERS = (
    "invalid apikey", "api key invalid", "not allowed",
    "too long", "forbidden", "not registered", "invalid phone",
)


def _callmebot_send(message, tag="msg"):
    """Invia un singolo messaggio a CallMeBot con log completo della risposta."""
    encoded = quote(message)
    url = (
        f"https://api.callmebot.com/whatsapp.php"
        f"?phone={CALLMEBOT_PHONE}&text={encoded}&apikey={CALLMEBOT_APIKEY}"
    )

    log.debug("[%s] Lunghezza messaggio: %d caratteri", tag, len(message))

    try:
        resp = requests.get(url, timeout=30)
        log.info(
            "[%s] HTTP %s — body: %s",
            tag, resp.status_code, resp.text.strip()[:300] or "<vuoto>",
        )

        if resp.status_code != 200:
            log.error("[%s] Invio fallito (HTTP non 200).", tag)
            return False

        body_lower = resp.text.lower()
        if any(k in body_lower for k in CALLMEBOT_ERROR_MARKERS):
            log.error("[%s] CallMeBot ha risposto con un errore: %s", tag, resp.text.strip())
            return False

        log.info("[%s] Messaggio accettato da CallMeBot.", tag)
        return True
    except Exception as e:
        log.exception("[%s] Eccezione durante l'invio: %s", tag, e)
        return False


def send_whatsapp(message):
    """Invia il messaggio, suddividendolo se supera il limite di CallMeBot."""
    if len(message) <= CALLMEBOT_MAX_LEN:
        _callmebot_send(message, tag="single")
        return

    log.warning(
        "Messaggio troppo lungo (%d car.): split in chunk da %d",
        len(message), CALLMEBOT_MAX_LEN,
    )
    chunks, current = [], ""
    for line in message.split("\n"):
        if len(current) + len(line) + 1 > CALLMEBOT_MAX_LEN:
            if current:
                chunks.append(current.rstrip())
            current = line + "\n"
        else:
            current += line + "\n"
    if current.strip():
        chunks.append(current.rstrip())

    total = len(chunks)
    log.info("Invio in %d parti.", total)
    for i, chunk in enumerate(chunks, start=1):
        header = f"({i}/{total}) " if total > 1 else ""
        ok = _callmebot_send(header + chunk, tag=f"part-{i}/{total}")
        if not ok:
            log.error("Interrompo lo split: la parte %d non è stata accettata.", i)
            break
        time.sleep(2)


# -------------------------------------------------------------------
# 5. VALIDAZIONE
# -------------------------------------------------------------------
def _validate_config(need_gemini=True, need_callmebot=True):
    """Verifica che le credenziali necessarie siano presenti."""
    missing = []
    if need_gemini and not GEMINI_API_KEY:
        missing.append("GEMINI_API_KEY")
    if need_callmebot and not CALLMEBOT_PHONE:
        missing.append("CALLMEBOT_PHONE")
    if need_callmebot and not CALLMEBOT_APIKEY:
        missing.append("CALLMEBOT_APIKEY")
    if missing:
        log.error("Credenziali mancanti: %s", ", ".join(missing))
        log.error("Imposta le variabili d'ambiente (o il file .env) prima di eseguire.")
        sys.exit(1)


# -------------------------------------------------------------------
# Nota: agent.py NON ha un main(): è un modulo importabile.
# collect.py e send.py lo importano e usano le sue funzioni.
# -------------------------------------------------------------------