#!/usr/bin/env python3
"""
Raccolta notizie AI e generazione del digest.
Eseguito alle 23:59: salva il risultato in digest.txt.
"""
import os
import logging
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from agent import (
    fetch_news,
    summarize_with_gemini,
    _validate_config,
    log,
)


def main():
    

    _validate_config(need_gemini=True, need_callmebot=False)
    log.info("=== Avvio raccolta ===")

    articles = fetch_news(hours=30, max_articles=40)
    log.info("Trovati %d articoli pertinenti.", len(articles))

    if not articles:
        summary = "Nessun nuovo tool AI rilevante nelle ultime 24 ore."
    else:
        summary = summarize_with_gemini(articles)

    oggi = datetime.now(ZoneInfo("Europe/Rome")).strftime("%d/%m/%Y")
    full_message = f"🛠️ *Nuovi tool AI del {oggi}*\n\n{summary}"

    with open("digest.txt", "w", encoding="utf-8") as f:
        f.write(full_message)
    log.info("Digest salvato in digest.txt (%d caratteri).", len(full_message))
    log.info("=== Fine raccolta ===")


if __name__ == "__main__":
    main()