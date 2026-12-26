import json
from datetime import datetime
import numpy as np
from PIL import Image, ImageFilter
from playwright.sync_api import sync_playwright

LOCALITA = [
    {"nome": "Pescocostanzo", "url": "https://www.skylinewebcams.com/it/webcam/italia/abruzzo/laquila/pescocostanzo.html"},
    {"nome": "Roccaraso", "url": "https://www.turismometeo.it/webcam/roccaraso-largo-luigi-savoia-clinica-dello-sci"},
    {"nome": "Ovindoli", "url": "https://www.prowebcam.it/webcam/ovindoli"},
    {"nome": "Capracotta", "url": "https://www.turismometeo.it/webcam/capracotta-prato-gentile-is"},
    {"nome": "Scuola di Sci Roccarasos", "url": "https://www.scuolasci.com/webcam/"},
    {"nome": "Scuola di Sci Roccaraso", "url": "https://youtu.be/Pfdw-ELSNBI"},
]


def analizza_webcam_completa(paths):
    frames = []
    terreno_frames = []

    for p in paths:
        img = Image.open(p).convert("L")
        img = img.filter(ImageFilter.GaussianBlur(radius=0.6))
        arr = np.array(img, dtype=np.float32)
        h, w = arr.shape

        # 1. Ritaglio centrale per i fiocchi in caduta
        crop_fiocchi = arr[int(h * 0.25):int(h * 0.72), int(w * 0.20):int(w * 0.78)]
        frames.append(crop_fiocchi)

        # 2. Ritaglio basso (dal 52% all'82% in verticale) per inquadrare SOLO il terreno/pista ed escludere il cielo
        crop_suolo = arr[int(h * 0.52):int(h * 0.82), int(w * 0.15):int(w * 0.85)]
        terreno_frames.append(crop_suolo)

    f1, f2, f3 = frames[0], frames[1], frames[2]
    diff12 = f2 - f1
    diff23 = f3 - f2

    # Calcolo fiocchi in caduta (tarato anche per neve debole)
    fiocchi_transienti = (diff12 > 22) & (diff23 < -22) & (f2 > 155)
    perc_fiocchi = (np.sum(fiocchi_transienti) / f2.size) * 100
    movimento_globale = np.mean(np.abs(diff12))

    # Calcolo manto nevoso a terra (pixel chiari > 175 nella fascia bassa del terreno)
    suolo = terreno_frames[1]
    perc_neve_terra = (np.sum(suolo > 175) / suolo.size) * 100

    # Classificazione manto nevoso al suolo
    if perc_neve_terra >= 55.0:
        stato_suolo = f"Innevamento continuo ({perc_neve_terra:.0f}%)"
    elif perc_neve_terra >= 20.0:
        stato_suolo = f"Innevamento parziale ({perc_neve_terra:.0f}%)"
    elif perc_neve_terra >= 5.0:
        stato_suolo = f"Tracce / chiazze ({perc_neve_terra:.0f}%)"
    else:
        stato_suolo = f"Suolo scoperto ({perc_neve_terra:.0f}%)"

    # Stato nevicata in atto
    if movimento_globale > 14.0:
        sta_nevicando = False
        dettagli = f"Video instabile/vento • Suolo: {stato_suolo}"
    elif 0.02 <= perc_fiocchi <= 8.0:
        sta_nevicando = True
        intensita = "Neve debole" if perc_fiocchi < 0.12 else "Neve in atto"
        dettagli = f"{intensita} • Suolo: {stato_suolo}"
    else:
        sta_nevicando = False
        dettagli = f"Nessuna nevicata • Suolo: {stato_suolo}"

    return sta_nevicando, dettagli, round(perc_neve_terra, 1), stato_suolo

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

            slug = nome.lower().replace(" ", "_")
            paths = []
            for i in range(3):
                fp = f"webcam_{slug}_{i}.png"
                page.screenshot(path=fp)
                paths.append(fp)
                if i < 2:
                    page.wait_for_timeout(800)

            snow, details, perc_terra, stato_suolo = analizza_webcam_completa(paths)

            risultati.append({
                "localita": nome,
                "snow": snow,
                "details": details,
                "manto_suolo": stato_suolo,
                "perc_suolo": perc_terra,
                "aggiornamento": datetime.now().strftime("%H:%M")
            })
            print(f" -> {nome}: {details}")

        except Exception as e:
            print(f"Errore su {nome}: {e}")
            risultati.append({"localita": nome, "errore": str(e)})

    browser.close()

with open("status.js", "w", encoding="utf-8") as f:
    json_str = json.dumps(risultati, ensure_ascii=False, indent=2)
    f.write(f"window.SNOW_STATUS = {json_str};\n")
