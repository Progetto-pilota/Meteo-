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



<script>
(async function aggiornaNotizieReali() {
  // 1. CRONACA ABRUZZO REALE (via Feed RSS ANSA Abruzzo)
  try {
    const rssUrl = encodeURIComponent("https://ansa.it");
    const resNews = await fetch(`https://rss2json.com{rssUrl}`);
    const dataNews = await resNews.json();

    if (dataNews.status === "ok" && dataNews.items && dataNews.items.length > 0) {
      const primaNotizia = dataNews.items[0];
      const titolo = primaNotizia.title;
      // Pulisce eventuali tag HTML dalla descrizione
      const tempDiv = document.createElement("div");
      tempDiv.innerHTML = primaNotizia.description || "";
      const testoPulito = (tempDiv.textContent || "").trim().slice(0, 130) + "...";

      const oraPub = new Date(primaNotizia.pubDate).toLocaleTimeString("it-IT", {
        hour: "2-digit",
        minute: "2-digit"
      });

      document.getElementById("vnews-1-titolo").textContent = titolo;
      document.getElementById("vnews-1-testo").textContent = testoPulito;
      document.getElementById("vnews-1-ora").textContent = `Fonte: ANSA Abruzzo • Oggi ${oraPub}`;
    }
  } catch (e) {
    console.warn("Errore caricamento cronaca:", e);
  }

  // 2. INFO METEO GIORNATA REALE (dati live da Open-Meteo per L'Aquila / Appennino)
  try {
    const resMeteo = await fetch(
      "https://open-meteo.com"
    );
    const dataMeteo = await resMeteo.json();

    if (dataMeteo.current && dataMeteo.daily) {
      const tempAttuale = Math.round(dataMeteo.current.temperature_2m);
      const vento = Math.round(dataMeteo.current.wind_speed_10m);
      const tMin = Math.round(dataMeteo.daily.temperature_2m_min[0]);
      const tMax = Math.round(dataMeteo.daily.temperature_2m_max[0]);
      const pioggiaNeve = dataMeteo.daily.precipitation_sum[0];

      const codiciMeteo = {
        0: "Cielo sereno", 1: "Prevalentemente sereno", 2: "Parzialmente nuvoloso",
        3: "Cielo coperto", 45: "Nebbia", 48: "Nebbia con brina",
        51: "Pioviggine debole", 61: "Pioggia debole", 63: "Pioggia moderata",
        71: "Neve debole in atto", 73: "Nevicata moderata", 75: "Neve forte",
        85: "Rovesci di neve"
      };
      const descCielo = codiciMeteo[dataMeteo.current.weather_code] || "Variabile";

      document.getElementById("vnews-2-titolo").textContent =
        `Meteo Abruzzo: ${descCielo} (${tempAttuale}°C)`;
      document.getElementById("vnews-2-testo").textContent =
        `Min ${tMin}°C / Max ${tMax}°C, vento a ${vento} km/h. Precipitazioni previste oggi: ${pioggiaNeve} mm.`;
      document.getElementById("vnews-2-ora").textContent =
        "Dati Meteo Live • Aggiornato ora";
    }
  } catch (e) {
    console.warn("Errore caricamento meteo giornata:", e);
  }

  // 3. INFO IMPIANTI SCI ABRUZZO (collega i dati reali dalle webcam + stato comprensori)
  try {
    const checkImpianti = () => {
      const lista = window.SNOW_STATUS || [];
      const nevicaOra = lista.filter(x => x.snow).map(x => x.localita);

      const titoloImpianti = nevicaOra.length > 0
        ? `Impianti Sci Abruzzo: neve fresca a ${nevicaOra.join(", ")}`
        : "Impianti Sci Abruzzo: bollettino Alto Sangro, Ovindoli e Campo Felice";

      const testoImpianti = nevicaOra.length > 0
        ? `Precipitazioni nevose rilevate dalle webcam. Controlla i bollettini ufficiali prima di salire in quota.`
        : `Monitoraggio comprensori Roccaraso-Alto Sangro, Ovindoli Monte Magnola, Campo Felice e Campo Imperatore.`;

      document.getElementById("vnews-3-titolo").textContent = titoloImpianti;
      document.getElementById("vnews-3-testo").textContent = testoImpianti;
      document.getElementById("vnews-3-ora").textContent = "Bollettino Comprensori • Oggi";
    };

    // Aspetta un attimo che status.js sia caricato, poi aggiorna la scheda 3
    setTimeout(checkImpianti, 1500);
  } catch (e) {
    console.warn("Errore aggiornamento impianti:", e);
  }
})();
</script>

