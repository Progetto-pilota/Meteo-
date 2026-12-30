import os
import json
from datetime import datetime
from typing import Literal
from playwright.sync_api import sync_playwright
from google import genai
from google.genai import types
from pydantic import BaseModel

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

class AnalisiMeteo(BaseModel):
    tipo_precipitazione: Literal["neve", "mista", "pioggia", "nessuna"]
    etichetta_stato: str
    intensita: str
    stato_suolo: str
    perc_suolo_stimata: int

LOCALITA = [
    {"nome": "Aremogna Pallottieri", "url": "https://www.turismometeo.it/webcam/roccaraso-aremogna-hotel-principessa-giovanna-pallottieri-macchione"},
    {"nome": "Roccaraso", "url": "https://www.turismometeo.it/webcam/roccaraso-largo-luigi-savoia-clinica-dello-sci"},
    {"nome": "Ovindoli", "url": "https://www.prowebcam.it/webcam/ovindoli"},
    {"nome": "Capracotta", "url": "https://www.turismometeo.it/webcam/capracotta-prato-gentile-is"},
    {"nome": "Scuola di Sci Roccaraso", "url": "https://www.scuolasci.com/webcam/"},
]

def analizza_webcam_con_ai(paths: list[str]):
    contenuti = []
    for p in paths:
        with open(p, "rb") as f:
            contenuti.append(types.Part.from_bytes(data=f.read(), mime_type="image/png"))

    prompt = (
        "Ti mostro due screenshot consecutivi della stessa webcam di montagna presi a 1 secondo di distanza. "
        "1) Confrontali per capire il tipo di precipitazione in corso:\n"
        "- 'neve': fiocchi bianchi lenti o irregolari in movimento, accumulo fresco.\n"
        "- 'pioggia': scie sottili e veloci davanti ai lampioni, gocce d'acqua sull'obiettivo della telecamera, "
        "asfalto/strade lucide e bagnate con riflessi luminosi.\n"
        "- 'mista': presenza simultanea di gocce/asfalto bagnato e fiocchi pesanti o bagnati.\n"
        "- 'nessuna': nessuna precipitazione visibile in corso.\n"
        "Ignora scritte, loghi o schermate di caricamento. Imposta 'etichetta_stato' scegliendo esattamente tra: "
        "'Sta nevicando', 'Pioggia mista a neve', 'Sta piovendo', 'Nessuna precipitazione'.\n"
        "2) Stima la percentuale di innevamento al suolo (da 0 a 100) guardando solo il terreno/piste ed escludendo nuvole, cielo o muri bianchi."
    )
    contenuti.append(prompt)

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=contenuti,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=AnalisiMeteo,
            temperature=0.1,
        ),
    )

    dati = AnalisiMeteo.model_validate_json(response.text)
    stato_suolo_completo = f"{dati.stato_suolo} ({dati.perc_suolo_stimata}%)"
    dettagli = f"{dati.intensita} • Suolo: {stato_suolo_completo}"
    
    return dati, dettagli, stato_suolo_completo

risultati = []

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        viewport={"width": 1280, "height": 800},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
    page = context.new_page()

    for luogo in LOCALITA:
        nome = luogo["nome"]
        url = luogo["url"]
        print(f"Controllo webcam {nome}...")

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(3000)

            for selettore_cookie in [
                "button:has-text('Accetta')",
                "button:has-text('Accept')",
                "button:has-text('Acconsento')",
                ".fc-cta-consent",
                "#onetrust-accept-btn-handler"
            ]:
                try:
                    btn = page.locator(selettore_cookie).first
                    if btn.is_visible(timeout=1000):
                        btn.click()
                        page.wait_for_timeout(1000)
                        break
                except Exception:
                    pass

            try:
                player = page.locator("video, .vjs-big-play-button, #webcam, .webcam-container").first
                if player.is_visible(timeout=2000):
                    player.click()
            except Exception:
                page.mouse.click(640, 400)

            page.wait_for_timeout(5000)

            # Scattiamo 2 foto a distanza di 1 secondo per l'AI
            slug = nome.lower().replace(" ", "_")
            paths = []
            for i in range(2):
                fp = f"webcam_{slug}_{i}.png"
                page.screenshot(path=fp)
                paths.append(fp)
                if i == 0:
                    page.wait_for_timeout(1000)

            dati, details, stato_suolo = analizza_webcam_con_ai(paths)

            risultati.append({
                "localita": nome,
                "snow": dati.tipo_precipitazione in ("neve", "mista"),
                "tipo_precipitazione": dati.tipo_precipitazione,
                "stato": dati.etichetta_stato,
                "details": details,
                "manto_suolo": stato_suolo,
                "perc_suolo": dati.perc_suolo_stimata,
                "aggiornamento": datetime.now().strftime("%H:%M")
            })
            print(f" -> {nome}: {dati.etichetta_stato} ({details})")

        except Exception as e:
            print(f"Errore su {nome}: {e}")
            risultati.append({"localita": nome, "errore": str(e)})

    browser.close()

with open("status.js", "w", encoding="utf-8") as f:
    json_str = json.dumps(risultati, ensure_ascii=False, indent=2)
    f.write(f"window.SNOW_STATUS = {json_str};\n")
