import json
from datetime import datetime
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

LOCALITA = [
    {"nome": "Pescocostanzo", "url": "https://skylinewebcams.com"},
    {"nome": "Roccaraso", "url": "https://turismometeo.it"},
    {"nome": "Ovindoli", "url": "https://skylinewebcams.com"},
    {"nome": "Capracotta", "url": "https://turismometeo.it"}
]

def analizza_pixel_neve(path_frame1, path_frame2):
    # Converte entrambi gli scatti in scala di grigi (luminosità 0-255)
    img1 = np.array(Image.open(path_frame1).convert("L"), dtype=np.float32)
    img2 = np.array(Image.open(path_frame2).convert("L"), dtype=np.float32)

    # Ritaglia solo la zona centrale dove si trova il riquadro del video live
    # (esclude intestazioni, menu laterali e barre pubblicitarie)
    h, w = img1.shape
    crop1 = img1[int(h * 0.22):int(h * 0.78), int(w * 0.15):int(w * 0.85)]
    crop2 = img2[int(h * 0.22):int(h * 0.78), int(w * 0.15):int(w * 0.85)]

    # Differenza assoluta di luminosità tra i due istanti
    diff = np.abs(crop2 - crop1)

    # Un fiocco in caduta crea un picco bianco (>175) e una variazione netta (>35) tra i due frame
    pixel_fiocchi = (diff > 35) & ((crop1 > 175) | (crop2 > 175))
    perc_movimento = (np.sum(pixel_fiocchi) / crop1.size) * 100

    # Percentuale totale di superficie chiara/innevata nell'inquadratura
    perc_bianco = (np.sum(crop2 > 190) / crop2.size) * 100

    # Soglia empirica: tra 0.15% e 15% di pixel bianchi in rapido movimento indica fiocchi in caduta
    sta_nevicando = bool(0.15 < perc_movimento < 15.0)

    if sta_nevicando:
        dettagli = f"Fiocchi rilevati ({perc_movimento:.2f}% pixel attivi)"
    else:
        dettagli = f"Nessuna precipitazione (bianco al suolo: {perc_bianco:.1f}%)"

    return sta_nevicando, dettagli

risultati = []

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 800})

    for luogo in LOCALITA:
        nome = luogo["nome"]
        url = luogo["url"]
        print(f"Controllo pixel {nome}...")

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

            # Attende il caricamento del flusso live
            page.wait_for_timeout(5000)

            slug = nome.lower().replace(" ", "_")
            f1_path = f"webcam_{slug}_1.png"
            f2_path = f"webcam_{slug}_2.png"

            # Acquisisce due fotogrammi ravvicinati per rilevare i fiocchi in caduta
            page.screenshot(path=f1_path)
            page.wait_for_timeout(1500)
            page.screenshot(path=f2_path)

            snow, details = analizza_pixel_neve(f1_path, f2_path)

            risultati.append({
                "localita": nome,
                "snow": snow,
                "details": details,
                "aggiornamento": datetime.now().strftime("%H:%M")
            })
            print(f" -> {nome}: snow={snow} | {details}")

        except Exception as e:
            print(f"Errore su {nome}: {e}")
            risultati.append({"localita": nome, "errore": str(e)})

    browser.close()

# Salva come variabile JS leggibile direttamente da index.html
with open("status.js", "w", encoding="utf-8") as f:
    json_str = json.dumps(risultati, ensure_ascii=False, indent=2)
    f.write(f"window.SNOW_STATUS = {json_str};\n")
