# 🛠️ AI Tools Digest

Un agente gratuito che ogni sera cerca su internet i **nuovi tool AI**, li riassume spiegando cosa fanno, e ogni mattina alle 08:00 ti invia il bollettino su **WhatsApp**.

Funziona **anche a PC spento**, grazie a GitHub Actions. Costo totale: **zero**.

---

## 🗺️ Come funziona il flusso

Il sistema è diviso in due momenti separati, per permetterti di ricevere il messaggio all'ora che preferisci:

1. **23:59 (ora italiana)** → GitHub avvia `collect.py`, che raccoglie le notizie e genera il digest salvandolo in `digest.txt`.
2. **08:00 (ora italiana) del giorno dopo** → GitHub avvia `send.py`, che legge `digest.txt` e lo invia su WhatsApp tramite CallMeBot.

GitHub Actions è il "cervello" che sveglia gli script agli orari giusti. Non serve tenere accesso il computer.

---

## 📁 I file del progetto

| File / Cartella | A cosa serve |
|---|---|
| **`agent.py`** | Il "motore" del progetto. Contiene tutte le funzioni principali: legge i feed RSS, filtra le notizie, chiama Google Gemini per il riassunto e gestisce l'invio con CallMeBot. **Non va eseguito da solo**, viene importato dagli altri script. |
| **`collect.py`** | Lo script che gira la sera (23:59). Raccoglie le notizie, chiede il riassunto a Gemini e salva il risultato nel file `digest.txt`. |
| **`send.py`** | Lo script che gira la mattina (08:00). Legge il file `digest.txt` e lo invia su WhatsApp. |
| **`digest.txt`** | Il "ponte" tra i due script. Contiene il testo del bollettino. Viene generato da `collect.py` e letto da `send.py`. Viene aggiornato automaticamente su GitHub. |
| **`requirements.txt`** | L'elenco delle librerie Python necessarie (feedparser, requests, google-genai, python-dotenv). |
| **`.github/workflows/digest.yml`** | La "sveglia" di GitHub. Contiene gli orari in cui far partire gli script e le istruzioni per farli girare su un server di GitHub. |
| **`.env`** | File **locale** (solo sul tuo PC) dove tieni le chiavi segrete (Gemini, CallMeBot). **NON va mai caricato su GitHub.** |
| **`.gitignore`** | Dice a Git quali file non devono essere caricati online. Include `.env` e i file temporanei di Python. |
| **`README.md`** | Questo file. Serve come promemoria per te e come documentazione per il progetto. |

---

## ⚙️ Come funziona il workflow di GitHub (`.github/workflows/digest.yml`)

Il file è diviso in due "lavori" (jobs) principali:

### 1. Il job `collect`
- Gira solo quando su GitHub arriva l'orario delle **22:59 UTC** o **21:59 UTC** (che corrispondono alle 23:59 italiane, invernali o estive).
- Scarica il codice, installa le librerie, esegue `collect.py`.
- Alla fine, salva il file `digest.txt` nel repository con un commit automatico.

### 2. Il job `send`
- Gira solo quando su GitHub arriva l'orario delle **07:00 UTC** o **06:00 UTC** (che corrispondono alle 08:00 italiane, invernali o estive).
- Scarica il codice, installa le librerie, esegue `send.py`.
- `send.py` legge `digest.txt` e ti invia il messaggio su WhatsApp.

### Perché ci sono 4 orari (cron) e non 2?
GitHub usa il fuso orario **UTC**, mentre l'Italia cambia ora due volte l'anno (legale e solare). Per evitare di modificare il file a marzo e ottobre, il workflow contiene sia gli orari "invernali" che quelli "estivi". Gli script (`collect.py` e `send.py`) hanno una "finestra oraria" di sicurezza: se vengono avviati ma non è l'ora italiana giusta, escono senza fare nulla.

---

## 🧪 Come testare in locale (senza aspettare gli orari)

Se vuoi provare a mano sul tuo computer, puoi lanciare gli script direttamente dal terminale. Poiché gli script controllano l'ora, puoi forzarli aggiungendo `SKIP_WINDOW=1` all'inizio del comando:

```bash
# 1. Genera il digest (crea o sovrascrive digest.txt)
SKIP_WINDOW=1 python collect.py

# 2. Controlla cosa ha scritto
cat digest.txt

# 3. Invia il messaggio su WhatsApp
SKIP_WINDOW=1 python send.py
```

Se non metti `SKIP_WINDOW=1`, gli script funzioneranno solo negli orari previsti (21:00-23:00 per `collect`, 07:00-09:00 per `send`).

---

## 🔑 Come sono configurate le chiavi (Secrets)

Le tue chiavi API (Gemini e CallMeBot) **non sono mai scritte nel codice**. Sono salvate in due posti:
1. In locale, nel file `.env` (che non viene mai caricato su GitHub).
2. Su GitHub, nei **Secrets** del repository (Settings → Secrets and variables → Actions).

Su GitHub ci sono esattamente tre Secrets:
- `GEMINI_API_KEY`
- `CALLMEBOT_PHONE` (il numero senza `+`, es. `393297751711`)
- `CALLMEBOT_APIKEY`

Se devi cambiarle, aggiorna sia il file `.env` locale sia i Secrets su GitHub.

---

## 🚨 Cose da sapere (manutenzione)

### Il repository va in "letargo" dopo 60 giorni di inattività
Se non c'è nessun commit per 60 giorni consecutivi (su un repository privato), GitHub **sospende i cron**. I messaggi smettono di arrivare. Per risolvere, basta fare un commit qualsiasi (anche una modifica a questo README) e i cron riprendono.

### Modifiche dal browser e conflitti Git
Se modifichi un file direttamente dal sito di GitHub mentre il workflow sta girando, il push automatico di `digest.txt` può fallire con l'errore `! [rejected]`. In quel caso, dal terminale del tuo PC, lancia:
```bash
git pull origin main
git push origin main
```
Questo riallinea tutto.

### Come vedere cosa è successo
Se un messaggio non arriva:
1. Vai sul repository GitHub → scheda **Actions**.
2. Clicca sull'ultimo run di "AI Tools Digest".
3. Se ci sono pallini rossi, clicca sul job fallito e leggi l'errore (di solito è "Credenziali mancanti" o un nome di modello Gemini non valido).

### Attenzione a WhatsApp/CallMeBot
CallMeBot ha un limite di circa **1.000 caratteri per messaggio**. Se Gemini genera un riassunto troppo lungo, lo script lo divide automaticamente in più messaggi. Per evitare split inutili, il prompt di Gemini gli chiede di stare sotto le 180 parole.

---

## 🛠️ Come personalizzare l'agente

Tutto si modifica in `agent.py`:

- **Cambiare le fonti**: modifica la lista `RSS_FEEDS`.
- **Cambiare i filtri**: modifica le liste `TOOL_KEYWORDS`, `AI_KEYWORDS` e `EXCLUDE_KEYWORDS`.
- **Cambiare il prompt**: modifica la variabile `prompt` dentro `summarize_with_gemini`.
- **Cambiare il modello Gemini**: modifica `GEMINI_MODEL` (es. `"gemini-3.5-flash-lite"`).

Dopo aver modificato `agent.py`:
1. Carica la modifica su GitHub (`git add agent.py && git commit -m "modifica" && git push`).
2. Fai un test manuale dalla scheda Actions se vuoi essere sicuro.

---

## 🆘 Problemi comuni e soluzioni

| Problema | Causa e soluzione |
|---|---|
| **Il messaggio non arriva** | Controlla l'attivazione di CallMeBot: il numero deve essere senza `+`, e devi aver inviato il messaggio di attivazione dal numero che vuoi ricevere. |
| **Errore `404 model not found`** | Il nome del modello in `GEMINI_MODEL` non è valido. Il log di GitHub ti suggerisce quello giusto. |
| **Errore "Permission denied"** | Su GitHub, in **Settings → Actions → General → Workflow permissions**, seleziona **Read and write permissions**. |
| **Il job `collect` fallisce con `! [rejected]`** | Hai modificato qualcosa dal browser. Risolvi con `git pull origin main` dal terminale e poi `git push origin main`. |
| **Nessun messaggio per due giorni** | Controlla se il repository è inattivo da 60 giorni. Fai un commit qualsiasi per riattivare i cron. |
| **Messaggio "Nessun nuovo tool AI rilevante"** | Il filtro non ha trovato notizie rilevanti nelle ultime 30 ore. Succede, soprattutto nei weekend. |