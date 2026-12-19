# Raport Sprint 2 — Echipa 5

> Responsabil: Project Manager (Panainte Bogdan-Dumitru) · Perioada: 25 noiembrie – 18 decembrie 2026 · Versiune finală, 19 decembrie 2026
> Sursa datelor: istoricul Git (toate branch-urile), issue-urile și PR-urile de pe GitHub, rularea testelor pe `main` și aplicația pornită pe placa #2 (16 dec.).

## 1. Pe scurt

Obiectivul Sprint 2 era **MVP-ul complet**: cache cu mod offline, setări pentru widget-uri, PIN și pornire automată în kiosk. **Obiectivul a fost atins parțial**: partea de date funcționează cap-coadă pe placă, dar email, setări, PIN și kiosk lipsesc.

| Obiectiv Sprint 2 | Stare la 18 dec. |
|---|---|
| Date reale + cache local + fallback offline (C2, C3) | ✅ Vremea (Open-Meteo), știrile RSS și cache-ul SQLite legate în aplicație (#72); pornire fără internet verificată |
| Aplicația rulează pe placa #2 cu touchscreen | ✅ Pornită manual pe 16 dec.: vreme și știri live, touch funcțional |
| Configurarea widget-urilor din UI | ❌ Neînceput (FE-2) |
| Autentificare PIN (C4) | ❌ Neînceput (SEC); `src/security/` e gol |
| Pornire automată în kiosk (C1) | ❌ Neînceput (DEVOPS); placa are OS, Wi-Fi și touch, dar fără serviciu systemd |
| Widget-ul de email | ❌ Clientul IMAP există (#41); lipsesc Mock-Email, `mail_service.py` (MAIL-2) și `EmailWidget` (FE-2) |

**Teste pe `main`: 328 trec, 1 sărit** (testul care așteaptă `scheduler.py`). La începutul sprintului erau 252.

## 2. Ce s-a integrat pe `main` (19 PR-uri)

| Data | PR | Ce conține | Autor |
|---|---|---|---|
| 16 dec. | #74 | Sursele RSS noi sunt verificate înainte de salvare (`422 INVALID_FEED`) | TL (Răzvan) |
| 16 dec. | #73 | Validarea fluxurilor RSS, tratarea `Retry-After` | DATA-WN (Rareș) |
| 16 dec. | #72 | Vremea, știrile și cache-ul SQLite reale în `default_services()`; `DATA_MODE=mock` pentru teste | TL (Răzvan) |
| 14 dec. | #53 | `report_generator.py` + 10 teste; ciorna raportului Sprint 2; riscuri și plan v1.1 | PM (Bogdan) |
| 10 dec. | #52 | `NewsWidget` | FE-1 (Mihnea) |
| 8 dec. | #41 | Conectorul IMAP/SSL și parserul de email, cu teste | MAIL-1 (Ioana) |
| 2 dec. | #34 | Cache SQLite: `cache_manager.py`, `ConfigStore`, TTL, telemetrie | CACHE (Andrei) |
| 2 dec. | #42 | `WeatherWidget`: curent, orar, zilnic | FE-1 (Mihnea) |
| 2 dec. | #43 | Planul de testare, testele de integrare API/offline, auditul tactil preliminar | QA (Sabin) |
| 2 dec. | #49 | Configurarea din `.env` nu mai poate bloca `/api/health` (D-03) | TL (Răzvan) |
| 2 dec. | #50, #51 | Starea „Fără date” la Vreme: specificație (D-04) și test | PM (Bogdan), QA (Sabin) |
| 28 nov. | #40 | `WidgetShell`, `useEnvelope`, eticheta de vârstă a datelor | FE-1 (Mihnea) |
| 28 nov. | #39 | Curățarea textului HTML din știri | DATA-WN (Rareș) |
| 25 nov. | #37 | `DashboardGrid` 800×480 + `StatusBar` | FE-1 (Mihnea) |
| 25 nov. | #38 | Interfața servită pe același port cu API-ul | TL (Răzvan) |
| 25 nov. | #36 | Contor automat de review-uri în issue-ul #7 | TL (Răzvan) |
| 25 nov. | #35 | Raportul Sprint 1 | PM (Bogdan) |

QA a raportat 5 defecte reale (#44–#48), toate rezolvate și închise în sprint.

## 3. În lucru, neintegrat

| Rol | Ce există | Ce lipsește |
|---|---|---|
| PM (Bogdan) | Funcționalitățile opționale: teme, notificări inteligente, citire cu voce tare + 9 teste (PR #75, deschis pe 17 dec.) | Review și merge (TL) |
| DEVOPS (Radu) | CI (`ci.yml`), `deploy.sh`, `rpi_metrics.py` pe `feat/devops-sprint1` (15 dec.) | Pull Request; conflict de rezolvat cu #72 în `app.py`; kiosk + systemd (#58) |
| CACHE (Andrei) | `scheduler.py` cu backoff, jitter, 429 și teste pe `feat/cache-scheduler` (25 nov.) | Pull Request (#25), deschis de 3 săptămâni |

## 4. Ce nu a fost început

| Rol | Membru | Taskuri | Impact |
|---|---|---|---|
| MAIL-2 | Mihai | Mock-Email (#20), `mail_service.py` (#21) | Blochează widget-ul de email |
| FE-2 | Ioan | `EmailWidget` (#16), `SettingsModal` (#60), ecranul PIN (#61), `PerformanceWidget` (#62) | Lipsesc 3 din 7 puncte de MVP; nu a acceptat invitația pe GitHub, issue-urile nu i se pot asigna |
| SEC | Adrian | `auth_manager.py` (#55), `credential_store.py` (#56), `security_model.md` (#57) | Pică C4 |

Toți trei au fost contactați pe 14 dec., cu termen de răspuns 16 dec. Niciunul nu are vreun commit la 19 dec.

## 5. Contribuții

Commit-uri proprii (fără merge-uri), pe `main` și pe branch-uri:

| Membru | Rol | În Sprint 2 | Total proiect | Ultimul commit | Review-uri |
|---|---|---|---|---|---|
| Mihnea | FE-1 | 13 | 16 | 9 dec. | — |
| Sabin | QA | 6 | 6 | 2 dec. | — |
| Răzvan | TL | 5 | 9 | 16 dec. | 25 + aprobări pe #72–#74 |
| Bogdan | PM | 5 | 7 | 16 dec. | 7 |
| Andrei | CACHE | 4 | 6 | 2 dec. | — |
| Rareș | DATA-WN | 3 | 9 | 15 dec. | — |
| Ioana | MAIL-1 | 3 | 3 | 2 dec. | — |
| Radu | DEVOPS | 1 | 1 | 15 dec. | — |
| Mihai, Ioan, Adrian | MAIL-2, FE-2, SEC | 0 | 0 | — | — |

## 6. Ce a mers bine

- **Integrarea s-a făcut:** aplicația nu mai rulează pe mock-uri; pe placă afișează vreme și știri reale și pornește fără internet.
- **Aplicația a rulat pe hardware:** Raspberry Pi OS, Wi-Fi, touchscreen și Chromium funcționează pe placa #2.
- **Ritm bun de review:** fiecare PR a trecut prin review; TL a depășit ținta de review-uri.
- **Testele au crescut** de la 252 la 328 și acoperă cazurile offline și erorile surselor.

## 7. Ce nu a mers

- **Trei roluri fără nicio contribuție** în două sprinturi (MAIL-2, FE-2, SEC), toate pe drumul critic al MVP-ului.
- **Lucru rămas pe branch-uri:** `scheduler.py` și munca DEVOPS nu au PR, deci nu sunt nici revizuite, nici integrate.
- **Kiosk-ul lipsește:** după fiecare repornire aplicația se pornește manual; parola userului `pi` o are doar DEVOPS.
- **Activitate scăzută după 2 dec.** la CACHE, MAIL-1 și QA (QA așteaptă placa).

## 8. Riscuri

`risk_register.md`, actualizat pe 19 dec.: R15 închis (integrarea #72); R3 parțial atenuat (placa rulează aplicația, kiosk-ul lipsește); R9 la scor maxim (termenul de 16 dec. a trecut fără răspuns); R17 nou (acces la placă dependent de o singură persoană).

## 9. Ce urmează (Sprint 3: 5–19 ianuarie)

**Măsuri de proces, aplicate acum:**
- Toate issue-urile deschise din Sprint 1 și 2 trec în milestone-ul Sprint 3.
- Coordonatorul e anunțat despre membrii fără contribuție; taskurile lor critice se redistribuie conform `project_plan.md`, secțiunea 4.1.
- Placa #2 trece la QA pentru teste pe hardware și revine la PM pe 16 ian. pentru repetiția demo-ului.

**Calendar:**

| Până la | Ce | Cine |
|---|---|---|
| 4 ian. | PR pentru `scheduler.py`; PR DEVOPS + kiosk; merge #75 | CACHE, DEVOPS, TL |
| 9 ian. | Mock-Email + `mail_service.py`, modulul SEC, `EmailWidget`, `SettingsModal`, ecranul PIN, `PerformanceWidget` | după redistribuire |
| 14 ian. | Măsurătorile din secțiunea 14 pe placă (`report_generator.py` pe testul de 60 min) | QA, PM |
| 16–19 ian. | Repetiție generală, video de backup, README și raportul Sprint 3 | PM, toți |
