# Raport de performanță și QA

> Responsabil: QA (Neculcea Sabin) · Stare: **schelet** — se completează pe măsură ce rulează testele (2 decembrie 2026)
> Metodele sunt descrise în [`test_plan.md`](test_plan.md); ID-urile T-xx sunt cele din [`widget_specifications.md`](widget_specifications.md), secțiunea 9.
> Regula raportului: aici intră doar valori măsurate. Un câmp gol înseamnă „încă nemăsurat”.

## 1. Mediul de test

| | Valoare |
|---|---|
| Placa | Raspberry Pi 4 Model B (#2), RAM: — |
| Sistem de operare | Raspberry Pi OS — (versiune), kernel — |
| Ecran | touchscreen —, rezoluție — (Î1, DEVOPS) |
| Rețea | Wi-Fi / Ethernet laborator — |
| Backend | Python —, commit — |
| Browser kiosk | Chromium — |
| Mod email | `MAIL_MODE=` — |

## 2. Teste automate

Rulare: `pytest -ra` (fără internet). Se actualizează după fiecare modul integrat.

| Data | Commit / ramuri | Trecute | Picate | Sărite | Observații |
|---|---|---|---|---|---|
| 2 dec. 2026 | `main` (`a3a13fb`) | 196 | 0 | 30 | testele de lanț așteaptă modulul CACHE |
| 2 dec. 2026 | `main` + PR #34 + scheduler + PR #41 (doar `test_api_and_offline.py`) | 87 | 4 | 0 | eșecurile sunt D-01 și D-02 |

## 3. Latența surselor vs. cache (T-22, cerința 14.1)

Minimum 50 de cereri pe sursă; datele vin din telemetria CACHE, prelucrate cu `scripts/report_generator.py`.

| Sursă | Mod | n | Medie (ms) | p95 (ms) | Min (ms) | Max (ms) |
|---|---|---|---|---|---|---|
| Email (`MAIL_MODE=`—) | sursă | | | | | |
| Email | cache | | | | | |
| Vreme (Open-Meteo) | sursă | | | | | |
| Vreme | cache | | | | | |
| Știri (RSS) | sursă | | | | | |
| Știri | cache | | | | | |

Rata de hit a cache-ului pe durata testului: email —, vreme —, știri —.

*Grafic: distribuția latențelor sursă vs. cache, pe fiecare sursă.*

## 4. Reziliența la pierderea conexiunii (T-13…T-16, cerința 14.2)

### 4.1 Defecte injectate automat

| Defect | Email | Vreme | Știri | Test |
|---|---|---|---|---|
| timeout | | | | `test_t16_failing_source_serves_cache_with_age` |
| HTTP 500 | | | | idem |
| HTTP 429 (+ `Retry-After`) | | | | idem + `test_t14_scheduler_honours_retry_after_and_resyncs` |
| cache gol, fără internet | | | | `test_t15_*` |

Se completează cu ✔ / ✘ după integrarea modulului CACHE în `main`.

### 4.2 Deconectare reală pe placa #2

| Rulare | Rețea | Până la „Offline” în bara de stare (s) | Insigna „Offline · acum X min” pe widget-uri | UI interactiv offline | Până la „Online” după reconectare (s) | Până la date proaspete (s) |
|---|---|---|---|---|---|---|
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |

## 5. Performanța pe Raspberry Pi 4 (T-01, T-24, cerința 14.3)

### 5.1 Timpul de pornire (T-01)

| Rulare | Alimentare → dashboard vizibil (s) | Alimentare → toate widget-urile cu date (s) | `systemd-analyze` (s) |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 3 | | | |

### 5.2 Rulare continuă de 60 de minute (T-24)

| Indicator | Început | Minim | Maxim | Medie | Final |
|---|---|---|---|---|---|
| Temperatură CPU (°C) | | | | | |
| Încărcare CPU (%) | | | | | |
| RAM folosit total (MB) | | | | | |
| Memorie backend (MB) | | | | | |
| Memorie Chromium (MB) | | | | | |

Panta memoriei în ultimele 30 de minute: backend — MB/min, Chromium — MB/min. Reporniri ale serviciului: —.

*Grafic: temperatură, CPU și RAM în timp.*

## 6. Reactivitatea interfeței (T-23)

Ținta: răspuns vizual sub 150 ms. Filmare la 240 fps, 20 de atingeri pe element.

| Element | Mediană (ms) | Maxim (ms) | Sub 150 ms |
|---|---|---|---|
| Filă de filtru email | | | |
| Rând de email | | | |
| Rând de știre | | | |
| Buton setări | | | |
| Tastă PIN | | | |

## 7. Auditul tactil și de accesibilitate

| # | Ecran / componentă | Problemă | Măsurat | Prag | Responsabil | Issue |
|---|---|---|---|---|---|---|
| | | | | | | |

## 8. Defecte

Lista completă, cu pașii de reproducere, e în [`test_plan.md`, secțiunea 11](test_plan.md#11-rezultatul-primei-rulări-2-decembrie-2026).

| ID | Pe scurt | Responsabil | Severitate | Stare |
|---|---|---|---|---|
| D-01 | cache gol + sursă blocată: cererea API așteaptă timeout-ul | CACHE | critic | deschis (PR #34) |
| D-02 | sursa căzută e reapelată la fiecare citire, fără backoff | CACHE | major | deschis (PR #34) |
| D-03 | comentarii în linie în `.env.example` → `/api/health` 500 / pornire eșuată | DEVOPS + TL | major | deschis |
| D-04 | vreme de rezervă cu 0 °C la prima pornire offline | PM + FE-1 | minor | deschis |

## 9. Concluzii pentru criteriile C1–C4

| Criteriu | Rezultat | Dovada |
|---|---|---|
| C1 | | §5.1, T-02 |
| C2 | | §2, T-03…T-10 |
| C3 | | §4 |
| C4 | | §2 (T-17…T-20), §3, §5 |
