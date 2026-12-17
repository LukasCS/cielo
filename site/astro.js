// Sun, Moon and dark hours in the browser: the same low-precision formulas as cielo/astro.py
// (Astronomical Almanac sections C and D; Meeus, Astronomical Algorithms).
const RAD = Math.PI / 180, J2000 = 2451545.0;
const norm = (d) => ((d % 360) + 360) % 360;
export const julianDay = (ms) => ms / 86400000 + 2440587.5;

export function sunEcliptic(jd) {
  const n = jd - J2000;
  const L = norm(280.460 + 0.9856474 * n), g = norm(357.528 + 0.9856003 * n) * RAD;
  return [norm(L + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)), 23.439 - 0.0000004 * n];
}

export function moonEcliptic(jd) {
  const T = (jd - J2000) / 36525;
  const s = (a, b) => Math.sin((a + b * T) * RAD), c = (a, b) => Math.cos((a + b * T) * RAD);
  const lam = 218.32 + 481267.881 * T + 6.29 * s(135.0, 477198.87) - 1.27 * s(259.3, -413335.36)
    + 0.66 * s(235.7, 890534.22) + 0.21 * s(269.9, 954397.74) - 0.19 * s(357.5, 35999.05) - 0.11 * s(186.5, 966404.03);
  const beta = 5.13 * s(93.3, 483202.02) + 0.28 * s(228.2, 960400.89) - 0.28 * s(318.3, 6003.15) - 0.17 * s(217.6, -407332.21);
  const par = 0.9508 + 0.0518 * c(135.0, 477198.87) + 0.0095 * c(259.3, -413335.36) + 0.0078 * c(235.7, 890534.22) + 0.0028 * c(269.9, 954397.74);
  return [norm(lam), beta, par];
}

function toEquatorial(lam, beta, eps) {
  const l = lam * RAD, b = beta * RAD, e = eps * RAD;
  const ra = Math.atan2(Math.sin(l) * Math.cos(e) - Math.tan(b) * Math.sin(e), Math.cos(l));
  const dec = Math.asin(Math.sin(b) * Math.cos(e) + Math.cos(b) * Math.sin(e) * Math.sin(l));
  return [norm(ra / RAD), dec / RAD];
}

function altitude(ra, dec, jd, lat, lon) {
  const n = jd - J2000, T = n / 36525;
  const lst = norm(280.46061837 + 360.98564736629 * n + 0.000387933 * T * T + lon);
  const ha = (lst - ra) * RAD, p = lat * RAD, d = dec * RAD;
  return Math.asin(Math.sin(p) * Math.sin(d) + Math.cos(p) * Math.cos(d) * Math.cos(ha)) / RAD;
}

export function sunAltitude(ms, lat, lon) {
  const jd = julianDay(ms), [lam, eps] = sunEcliptic(jd), [ra, dec] = toEquatorial(lam, 0, eps);
  return altitude(ra, dec, jd, lat, lon);
}

export function moonAltitude(ms, lat, lon) {
  const jd = julianDay(ms), [lam, beta, par] = moonEcliptic(jd), [, eps] = sunEcliptic(jd);
  const [ra, dec] = toEquatorial(lam, beta, eps), h = altitude(ra, dec, jd, lat, lon);
  return h - par * Math.cos(h * RAD);
}

export function moonIllumination(ms) {
  const jd = julianDay(ms), [ls] = sunEcliptic(jd), [lm, bm] = moonEcliptic(jd);
  const psi = Math.acos(Math.max(-1, Math.min(1, Math.cos(bm * RAD) * Math.cos((lm - ls) * RAD))));
  return (1 + Math.cos(Math.PI - psi)) / 2;
}

// UTC milliseconds of a wall-clock time in an IANA time zone.
export function zoned(y, m, d, h, min, tz) {
  let guess = Date.UTC(y, m - 1, d, h, min);
  for (let i = 0; i < 3; i++) {
    const parts = Object.fromEntries(new Intl.DateTimeFormat("en-US", { timeZone: tz, hourCycle: "h23",
      year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" })
      .formatToParts(new Date(guess)).map((p) => [p.type, p.value]));
    const shown = Date.UTC(+parts.year, +parts.month - 1, +parts.day, +parts.hour, +parts.minute);
    guess += Date.UTC(y, m - 1, d, h, min) - shown;
  }
  return guess;
}

const hhmm = (ms, tz) => new Intl.DateTimeFormat("en-GB", { timeZone: tz, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(new Date(ms));

export function night(lat, lon, isoDate, tz = "America/Santiago", stepMin = 5) {
  const [y, m, d] = isoDate.split("-").map(Number);
  // Local noon to the next local noon: 23 or 25 hours on the nights the clocks change.
  const next = new Date(Date.UTC(y, m - 1, d + 1));
  const [ny, nm, nd] = [next.getUTCFullYear(), next.getUTCMonth() + 1, next.getUTCDate()];
  const start = zoned(y, m, d, 12, 0, tz), end = zoned(ny, nm, nd, 12, 0, tz), step = stepMin * 60000;
  let dark = 0, moonless = 0, first = null, last = null;
  for (let i = 0; i < Math.round((end - start) / step); i++) {
    const t = start + i * step + step / 2;
    if (sunAltitude(t, lat, lon) < -18) {
      dark++; if (first === null) first = t; last = t;
      if (moonAltitude(t, lat, lon) < -0.833) moonless++;
    }
  }
  const midnight = zoned(ny, nm, nd, 0, 0, tz);
  const h = stepMin / 60, r2 = (x) => Math.round(x * 100) / 100;
  return { dark_hours: r2(dark * h), moonless_dark_hours: r2(moonless * h),
    moon_illumination: Math.round(moonIllumination(midnight) * 1000) / 1000,
    dark_start: first === null ? null : hhmm(first - step / 2, tz),
    dark_end: last === null ? null : hhmm(last + step / 2, tz) };
}

export function score(cloud, dark, moonless, illum) {
  if (dark <= 0) return 0;
  const sky = (moonless + (dark - moonless) * (1 - illum)) / dark;
  return Math.round(100 * Math.pow(Math.max(0, 1 - cloud / 100), 1.5) * (0.4 + 0.6 * sky));
}

export const label = (v) => (v >= 75 ? "excellent" : v >= 50 ? "good" : v >= 25 ? "fair" : "poor");
