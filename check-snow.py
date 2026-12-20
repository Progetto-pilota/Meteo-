<script>
(async function aggiornaNotizieReali() {
  // 1. CRONACA ABRUZZO REALE (via Feed RSS ANSA Abruzzo)
  try {
    const feedAnSa = "https://ansa.it";
    const endpointNews = "https://rss2json.com" + encodeURIComponent(feedAnSa);
    const resNews = await fetch(endpointNews);
    const dataNews = await resNews.json();

    if (dataNews.status === "ok" && dataNews.items && dataNews.items.length > 0) {
      const primaNotizia = dataNews.items[0];
      const titolo = primaNotizia.title;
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
    const urlMeteo = "https://open-meteo.com"
      + "?latitude=42.35&longitude=13.40"
      + "&current=temperature_2m,wind_speed_10m,weather_code"
      + "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum"
      + "&timezone=Europe%2FRome";

    const resMeteo = await fetch(urlMeteo);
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

    setTimeout(checkImpianti, 1500);
  } catch (e) {
    console.warn("Errore aggiornamento impianti:", e);
  }
})();
</script>
