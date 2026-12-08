import os
import json
from datetime import datetime
from playwright.sync_api import sync_playwright
from google import genai
from PIL import Image

# 1. Definisci qui le tue 5 località
LOCALITA = [
    {"nome": "Pescocostanzo", "url": "https://www.skylinewebcams.com/it/webcam/italia/abruzzo/laquila/pescocostanzo.html"},
    {"nome": "Roccaraso", "url": "https://www.turismometeo.it/webcam/roccaraso-largo-luigi-savoia-clinica-dello-sci"},
    {"nome": "Ovindoli", "url": "https://www.skylinewebcams.com/it/webcam/italia/abruzzo/laquila/ovindoli.html"},
    {"nome": "Capracotta", "url": "https://www.turismometeo.it/webcam/capracotta-veduta-skyline-da-hotel-montecampo-is"}
]

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
risultati = []

with sync_playwright() as p:
    # Apriamo il browser UNA sola volta per risparmiare tempo e memoria
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 800})

    for luogo in LOCALITA:
        nome = luogo["nome"]
        url = luogo["url"]
        print(f"Controllo {nome}...")

        try:
            page.goto(url, timeout=30000)
            page.wait_for_timeout(3000)

            # Chiude eventuali cookie (di solito serve solo alla prima pagina)
            try:
                page.locator("button:has-text('Accetta'), button:has-text('Accept'), .fc-cta-consent").first.click(timeout=2000)
            except:
                pass

            # Avvia il player video
            try:
                page.locator("#webcam, .webcam-container, video").first.click(timeout=3000)
            except:
                page.mouse.click(640, 400)

            # Aspetta che parta lo streaming e scatta
            page.wait_for_timeout(6000)
            img_path = f"webcam_{nome.lower().replace(' ', '_')}.png"
            page.screenshot(path=img_path)

            # 2. Analisi AI dinamica per la località corrente
            img = Image.open(img_path)
            prompt = f"""
            Guarda il riquadro del video live in questa schermata di una webcam a {nome}.
            Rispondi SOLO con un oggetto JSON valido con questo formato esatto, senza markdown:
            {{"snow": true/false, "details": "breve descrizione in italiano di max 10 parole"}}
            Imposta "snow" su true SOLO se vedi fiocchi che cadono o neve fresca che si sta accumulando ora.
            """

            ai_response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=[img, prompt]
)

            

            # Pulisce e salva il risultato della singola località
            testo_pulito = ai_response.text.strip().removeprefix("```json").removesuffix("```").strip()
            status_ai = json.loads(testo_pulito)
            status_ai["localita"] = nome
            status_ai["aggiornamento"] = datetime.now().strftime("%H:%M")
            risultati.append(status_ai)

        except Exception as e:
            risultati.append({"localita": nome, "errore": str(e)})

    browser.close()

# 3. Salva tutto nel file status.js per leggerlo dal tuo index.html
with open("status.js", "w", encoding="utf-8") as f:
    json.dump(risultati, f, ensure_ascii=False, indent=2)
