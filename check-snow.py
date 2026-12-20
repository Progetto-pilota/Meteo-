import json
from datetime import datetime
import numpy as np
from PIL import Image, ImageFilter
from playwright.sync_api import sync_playwright

LOCALITA = [
    {"nome": "Pescocostanzo", "url": "https://skylinewebcams.com"},
    {"nome": "Roccaraso", "url": "https://turismometeo.it"},
    {"nome": "Ovindoli", "url": "https://skylinewebcams.com"},
    {"nome": "Capracotta", "url": "https://turismometeo.it"}
]

def analizza_pixel_neve(paths):
    frames = []
    for p in paths:
        img = Image.open(p).convert("L")
        # Leggera sfocatura per eliminare la granulosità/rumore notturno del sensore
        img = img.filter(ImageFilter.GaussianBlur(radius=1))
        arr = np.array(img, dtype=np.float32)
        h, w = arr.shape
        # Ritaglio stretto sul cuore del video (esclude banner, orologi e bordi)
        crop = arr[int(h * 0.28):int(h * 0.70), int(w * 0.20):int(w * 0.75)]
        frames.append(crop)

    f1, f2, f3 = frames[0], frames[1], frames[2]

    # Calcola le differenze tra frame consecutivi
    diff12 = f2 - f1
    diff23 = f3 - f2

    # Un fiocco in caduta appare nel frame 2 (più chiaro di almeno +45 rispetto a f1)
    # e scompare nel frame 3 (più scuro di almeno -45 rispetto a f2), con luminosità > 185
    fiocchi_transienti = (diff12 > 45) & (diff23 < -45) & (f2 > 185)
    perc_fiocchi = (np.sum(fiocchi_transienti) / f2.size) * 100

    # Controlla se l'intera immagine si è mossa (es. vento forte sulla telecamera o cambio schermata)
    movimento_globale = np.mean(np.abs(diff12))

    # Percentuale di bianco statico (neve già presente al suolo)
    perc_bianco = (np.sum(f2 > 195) / f2.size) * 100

    # Scarta se la telecamera trema troppo (movimento_globale > 12) o se i fiocchi sono sotto soglia (0.08%)
    if movimento_globale > 12.0:
        sta_nevicando = False
        dettagli = f"Video instabile/vento (bianco al suolo: {perc_bianco:.1f}%)"
    elif 0.08 <= perc_fiocchi <= 6.0:
        sta_nevicando = True
        dettagli = f"Neve in atto ({perc_fiocchi:.2f}% fiocchi rilevati)"
    else:
        sta_nevicando = False
        dettagli = f"Nessuna nevicata (bianco al suolo: {perc_bianco:.1f}%)"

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

            page.wait_for_timeout(5000)

            slug = nome.lower().replace(" ", "_")
            paths = []
            # Acquisisce 3 fotogrammi a 800ms di distanza
            for i in range(3):
                fp = f"webcam_{slug}_{i}.png"
                page.screenshot(path=fp)
                paths.append(fp)
                if i < 2:
                    page.wait_for_timeout(800)

            snow, details = analizza_pixel_neve(paths)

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

with open("status.js", "w", encoding="utf-8") as f:
    json_str = json.dumps(risultati, ensure_ascii=False, indent=2)
    f.write(f"window.SNOW_STATUS = {json_str};\n")
