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

# Finestra oraria italiana in cui questo script può girare.
# Utile per gestire ora legale/solare con cron fissi in UTC.
# Se l'ora italiana non è tra 21 e 23, lo script esce senza fare nulla.
def _in_italian_window(start_hour=21, end_hour=23):
    # Permette di saltare il controllo in locale: SKIP_WINDOW=1 python collect.py
    if os.environ.get("SKIP_WINDOW") == "1":
        log.info("SKIP_WINDOW=1: salto il controllo della finestra oraria.")
        return True
    now_rome = datetime.now(ZoneInfo("Europe/Rome"))
    if start_hour <= now_rome.hour <= end_hour:
        return True
    log.info(
        "Fuori finestra (ora italiana: %s): esco senza fare nulla.",
        now_rome.strftime("%H:%M"),
    )
    return False
    
    now_rome = datetime.now(ZoneInfo("Europe/Rome"))
    if start_hour <= now_rome.hour <= end_hour:
        return True
    log.info(
        "Fuori finestra (ora italiana: %s): esco senza fare nulla.",
        now_rome.strftime("%H:%M"),
    )
    return False


def main():
    if not _in_italian_window(21, 23):
        return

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