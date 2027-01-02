(() => {
  "use strict";

  const WEATHER_CLASSES = [
    "weather-rain",
    "weather-snow",
    "weather-cloudy",
    "weather-overcast",
    "weather-partly",
    "weather-fog",
    "weather-wind",
    "weather-storm",
  ];

  function parseWindMph(windSpeed) {
    const text = String(windSpeed || "");
    const nums = text.match(/\d+(?:\.\d+)?/g) || [];
    if (!nums.length) return 0;
    let value = Math.max(...nums.map((n) => parseFloat(n)));
    if (/km/i.test(text)) value *= 0.621371;
    return value;
  }

  function classifyWeather(shortForecast, windSpeed) {
    const f = String(shortForecast || "").toLowerCase();
    const snow = /snow|flurr|sleet|wintry|freezing rain|ice/.test(f);
    const storm = /thunder|lightning|storm/.test(f);
    const rain = !snow && (/rain|shower|drizzle|precip/.test(f) || storm);
    const mostlyClear = /mostly sunny|mostly clear/.test(f);
    const partlyMention = /partly|scattered clouds/.test(f);
    const partly = partlyMention || mostlyClear;
    const overcast =
      storm ||
      rain ||
      snow ||
      /overcast|mostly cloudy/.test(f) ||
      (/cloudy/.test(f) && !partlyMention);
    const cloudy = overcast || partlyMention || /cloud/.test(f);
    const fog = /fog|mist|haze/.test(f);
    const windMph = parseWindMph(windSpeed);
    const wind = /breez|\bwind|gust/.test(f) || windMph >= 12;
    return { rain, snow, cloudy, overcast, partly, fog, wind, storm };
  }

  function timeInfo(payload) {
    const cel = payload && payload.celestial;
    if (!cel || !cel.phase) return null;
    const label = cel.phase.charAt(0).toUpperCase() + cel.phase.slice(1);
    return { cls: `time-${cel.phase}`, label };
  }

  function moonPath(phase, northern = true) {
    const p = ((Number(phase) || 0) % 1 + 1) % 1;
    const R = 46;
    const cx = 50;
    const cy = 50;
    const steps = 24;
    const litSide = (p < 0.5 ? 1 : -1) * (northern ? 1 : -1);
    const cos = Math.cos(2 * Math.PI * p);
    const outerSign = litSide;
    const termSign = litSide * cos;
    const points = [];
    for (let i = 0; i <= steps; i += 1) {
      const y = -R + (2 * R * i) / steps;
      const t = Math.sqrt(Math.max(0, 1 - (y / R) ** 2));
      points.push([cx + outerSign * R * t, cy + y]);
    }
    for (let i = steps; i >= 0; i -= 1) {
      const y = -R + (2 * R * i) / steps;
      const t = Math.sqrt(Math.max(0, 1 - (y / R) ** 2));
      points.push([cx + termSign * R * t, cy + y]);
    }
    if (points.every(([x, y]) => Math.abs(x - cx) < 0.05 && Math.abs(y - cy) > 0) && p < 0.01) {
      return "";
    }
    return (
      points
        .map(([x, y], index) => `${index === 0 ? "M" : "L"} ${x.toFixed(2)} ${y.toFixed(2)}`)
        .join(" ") + " Z"
    );
  }

  function seedParticles() {
    const rain = document.getElementById("meadow-rain");
    if (rain && !rain.childElementCount) {
      for (let i = 0; i < 26; i += 1) {
        const span = document.createElement("span");
        span.style.left = `${(i * 37 + 11) % 100}%`;
        span.style.animationDuration = `${(0.55 + ((i * 17) % 35) / 100).toFixed(2)}s`;
        span.style.animationDelay = `${(-(i * 0.13) % 2).toFixed(2)}s`;
        span.style.opacity = `${(0.35 + ((i * 7) % 50) / 100).toFixed(2)}`;
        rain.appendChild(span);
      }
    }
    const snow = document.getElementById("meadow-snow");
    if (snow && !snow.childElementCount) {
      for (let i = 0; i < 26; i += 1) {
        const span = document.createElement("span");
        const size = 3 + ((i * 5) % 4);
        span.style.left = `${(i * 41 + 7) % 100}%`;
        span.style.width = `${size}px`;
        span.style.height = `${size}px`;
        span.style.animationDuration = `${(7 + ((i * 11) % 9) + (i % 3) * 0.6).toFixed(1)}s`;
        span.style.animationDelay = `${(-(i * 0.71) % 14).toFixed(2)}s`;
        span.style.opacity = `${(0.55 + ((i * 3) % 40) / 100).toFixed(2)}`;
        if (i % 2) span.classList.add("snow-b");
        snow.appendChild(span);
      }
    }
    const wind = document.getElementById("meadow-wind");
    if (wind && !wind.childElementCount) {
      const tops = [16, 29, 42, 55, 68, 23, 49];
      for (let i = 0; i < tops.length; i += 1) {
        const span = document.createElement("span");
        span.style.top = `${tops[i]}%`;
        span.style.animationDuration = `${(3.6 + (i % 4) * 0.7).toFixed(1)}s`;
        span.style.animationDelay = `${(-i * 0.8).toFixed(2)}s`;
        wind.appendChild(span);
      }
    }
  }

  function update(payload) {
    const stage = document.getElementById("stage");
    if (!stage) return;
    const cel = (payload && payload.celestial) || null;
    if (cel) {
      if (cel.sun) {
        stage.style.setProperty("--sun-x", `${Number(cel.sun.x) || 50}%`);
        stage.style.setProperty("--sun-y", `${Number(cel.sun.y) || 12}%`);
      }
      if (cel.moon) {
        const scale = Number(cel.moon.size_scale) || 1;
        stage.style.setProperty("--moon-scale", String(scale));
        const lit = document.getElementById("meadow-moon-lit");
        if (lit) {
          lit.setAttribute("d", moonPath(cel.moon.phase, cel.moon.north !== false));
        }
        const moon = document.getElementById("meadow-moon");
        if (moon) {
          const illum = Math.round((Number(cel.moon.illumination) || 0) * 100);
          const diam = Number(cel.moon.angular_diameter_arcmin || 0);
          moon.title = `${cel.moon.name} · ${illum}% lit · ${diam.toFixed(1)}′ across`;
        }
      }
    }
    const config = (payload && payload.config) || null;
    const weatherEnabled = config ? config.weather_enabled !== false : Boolean(payload && payload.weather);
    const weather = weatherEnabled ? payload && payload.weather : null;
    const fx = classifyWeather(
      weather && weather.short_forecast,
      weather && weather.wind_speed
    );
    for (const cls of WEATHER_CLASSES) {
      stage.classList.toggle(cls, Boolean(fx[cls.replace("weather-", "")]));
    }
  }

  function init() {
    seedParticles();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  window.MoteScene = { update, timeInfo, classifyWeather, moonPath, parseWindMph, init };
})();
