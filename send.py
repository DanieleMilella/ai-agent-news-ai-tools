#!/usr/bin/env python3
"""
Invio del digest su WhatsApp tramite CallMeBot.
Eseguito alle 08:00: legge digest.txt e lo invia.
"""

import os
import sys
import time
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from urllib.parse import quote
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("ai-tools-sender")

CALLMEBOT_PHONE  = os.environ.get("CALLMEBOT_PHONE", "")
CALLMEBOT_APIKEY = os.environ.get("CALLMEBOT_APIKEY", "")
CALLMEBOT_MAX_LEN = 900

CALLMEBOT_ERROR_MARKERS = (
    "invalid apikey", "api key invalid", "not allowed",
    "too long", "forbidden", "not registered", "invalid phone",
)


def _callmebot_send(message, tag="msg"):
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
        if any(k in resp.text.lower() for k in CALLMEBOT_ERROR_MARKERS):
            log.error("[%s] CallMeBot ha risposto con un errore: %s", tag, resp.text.strip())
            return False
        log.info("[%s] Messaggio accettato da CallMeBot.", tag)
        return True
    except Exception as e:
        log.exception("[%s] Eccezione durante l'invio: %s", tag, e)
        return False


def send_whatsapp(message):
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
        if not _callmebot_send(header + chunk, tag=f"part-{i}/{total}"):
            log.error("Interrompo lo split alla parte %d.", i)
            break
        time.sleep(2)


def _in_italian_window(start_hour=7, end_hour=9):
    """Finestra oraria italiana per l'invio (gestisce ora legale/solare)."""
    # Permette di saltare il controllo in locale: SKIP_WINDOW=1 python send.py
    if os.environ.get("SKIP_WINDOW") == "1":
        log.info("SKIP_WINDOW=1: salto il controllo della finestra oraria.")
        return True
    now_rome = datetime.now(ZoneInfo("Europe/Rome"))
    if start_hour <= now_rome.hour <= end_hour:
        return True
    log.info(
        "Fuori finestra (ora italiana: %s): esco senza inviare.",
        now_rome.strftime("%H:%M"),
    )
    return False
    """Finestra oraria italiana per l'invio (gestisce ora legale/solare)."""
    now_rome = datetime.now(ZoneInfo("Europe/Rome"))
    if start_hour <= now_rome.hour <= end_hour:
        return True
    log.info(
        "Fuori finestra (ora italiana: %s): esco senza inviare.",
        now_rome.strftime("%H:%M"),
    )
    return False
    """Finestra oraria italiana per l'invio (gestisce ora legale/solare)."""
    now_rome = datetime.now(ZoneInfo("Europe/Rome"))
    if start_hour <= now_rome.hour <= end_hour:
        return True
    log.info(
        "Fuori finestra (ora italiana: %s): esco senza inviare.",
        now_rome.strftime("%H:%M"),
    )
    return False


def main():
    if not _in_italian_window(7, 9):
        return

    missing = [k for k, v in {
        "CALLMEBOT_PHONE": CALLMEBOT_PHONE,
        "CALLMEBOT_APIKEY": CALLMEBOT_APIKEY,
    }.items() if not v]
    if missing:
        log.error("Credenziali mancanti: %s", ", ".join(missing))
        sys.exit(1)

    if not os.path.exists("digest.txt"):
        log.error("digest.txt non trovato: il job collect è stato eseguito?")
        sys.exit(1)

    with open("digest.txt", "r", encoding="utf-8") as f:
        message = f.read().strip()

    if not message:
        log.error("digest.txt è vuoto.")
        sys.exit(1)

    log.info("Invio del digest (%d caratteri)...", len(message))
    send_whatsapp(message)
    log.info("=== Fine invio ===")


if __name__ == "__main__":
    main()