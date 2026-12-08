import os
import json
from datetime import datetime
from playwright.sync_api import sync_playwright
from google import genai
from google.genai import types
from PIL import Image

LOCALITA = [
    {"nome": "Pescocostanzo", "url": "https://www.skylinewebcams.com/it/webcam/italia/abruzzo/laquila/pescocostanzo.html"},
    {"nome": "Roccaraso", "url": "https://www.turismometeo.it/webcam/roccaraso-largo-luigi-savoia-clinica-dello-sci"},
    {"nome": "Ovindoli", "url": "https://www.skylinewebcams.com/it/webcam/italia/abruzzo/laquila/ovindoli.html"},
    {"nome": "Capracotta", "url": "https://www.turismometeo.it/webcam/capracotta-veduta-skyline-da-hotel-montecampo-is"}
]

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
risultati = []

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 800})

    for luogo in LOCALITA:
        nome = luogo["nome"]
        url = luogo["url"]
        print(f"Controllo {nome}...")

        try:
            page.goto(url, timeout=30000)
            page.wait_for_timeout(3000)

            try:
                page.locator("button:has-text('Accetta'), button:has-text('Accept'), .fc-cta-consent").first.click(timeout=2000)
            except:
                pass

            try:
                page.locator("#webcam, .webcam-container, video").first.click(timeout=3000)
            except:
                page.mouse.click(640, 400)

            page.wait_for_timeout(6000)
            img_path = f"webcam_{nome.lower().replace(' ', '_')}.png"
            page.screenshot(path=img_path)

            img = Image.open(img_path)
            prompt = f"""
            Guarda il riquadro del video live in questa schermata di una webcam a {nome}.
            Rispondi con un oggetto JSON con questo formato:
            {{"snow": true/false, "details": "breve descrizione in italiano di max 10 parole"}}
            Imposta "snow" su true SOLO se vedi fiocchi che cadono o neve fresca che si sta accumulando ora.
            """

            ai_response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=[img, prompt],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json"
                )
            )

            status_ai = json.loads(ai_response.text)
            status_ai["localita"] = nome
            status_ai["aggiornamento"] = datetime.now().strftime("%H:%M")
            risultati.append(status_ai)

        except Exception as e:
            print(f"Errore su {nome}: {e}")
            risultati.append({"localita": nome, "errore": str(e)})

    browser.close()

# Salva come variabile JS leggibile direttamente da index.html
with open("status.js", "w", encoding="utf-8") as f:
    json_str = json.dumps(risultati, ensure_ascii=False, indent=2)
    f.write(f"window.SNOW_STATUS = {json_str};\n")
