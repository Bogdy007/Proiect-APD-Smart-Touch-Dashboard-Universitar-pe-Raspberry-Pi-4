# Funcționalități opționale (secțiunea 13)

> Responsabil: PM (Panainte Bogdan-Dumitru) · Sprint 2–3

Trei din cele patru funcționalități avansate opționale sunt implementate în frontend. Comenzile vocale nu sunt implementate: placa #2 nu are microfon.

| Funcționalitate | Unde se vede | Fișiere |
|---|---|---|
| Teme vizuale | Butonul „Afișare” (◐) din bara de stare → Temă | `styles/themes.css`, `utils/theme.js`, `hooks/useTheme.js` |
| Notificări inteligente | Banda de alertă de sub bara de stare | `utils/alerts.js`, `hooks/useAlerts.js`, `components/AlertBanner/` |
| Sinteză vocală (TTS) | Butoanele cu difuzor: Vreme, panoul unei știri, alerta, „Citește rezumatul zilei” | `utils/speech.js`, `utils/daySummary.js`, `components/SpeakButton/` |

Preferințele (tema, sunetul alertelor, alertele văzute) se păstrează pe dispozitiv, în `localStorage`. Backend-ul nu se schimbă.

## Teme

| Temă | Comportament |
|---|---|
| Auto (implicit) | Zi între 07:00 și 19:00 (ora plăcii), Noapte în rest |
| Zi | Fundal deschis, text închis |
| Noapte | Paleta inițială a proiectului |
| Contrast | Alb pe negru, contururi groase, accent galben |

## Notificări inteligente

O alertă apare o singură dată. După „Am văzut” nu mai revine; alertele de vreme revin a doua zi, dacă situația persistă. Urgentele se afișează primele, iar „+N” arată câte mai sunt.

| Regulă | Nivel |
|---|---|
| Furtună acum (`condition = thunderstorm`) | urgent |
| Furtună în prognoza pe următoarele 6 ore | avertizare |
| Vânt ≥ 55 km/h | urgent |
| Temperatură ≤ −15 °C (ger) sau ≥ 35 °C (caniculă) | avertizare |
| Email prioritar necitit (`is_priority`, `!is_read`) | urgent |

Pragurile sunt în `WEATHER_RULES` (`utils/alerts.js`). La fiecare alertă nouă se aude un semnal scurt (Web Audio), care se poate opri din meniul „Afișare”. Browserul pornește sunetul doar după prima atingere a ecranului.

## Sinteză vocală

Folosește Web Speech API din Chromium, cu o voce românească dacă există. Dacă dispozitivul nu are nicio voce, butoanele cu difuzor nu apar, iar meniul „Afișare” spune că citirea nu e disponibilă.

Pe Raspberry Pi OS (necesită `sudo`, o singură dată):

```bash
sudo apt install -y speech-dispatcher espeak-ng
```

Chromium trebuie pornit cu `--enable-speech-dispatcher` (de adăugat și în comanda de kiosk). Sunetul iese pe mufa jack de 3,5 mm sau pe HDMI.

## Teste

```bash
cd src/frontend
npm test
```

9 teste pentru regulile de alertă, alegerea temei și textul citit (`tests/alerts.test.js`).
