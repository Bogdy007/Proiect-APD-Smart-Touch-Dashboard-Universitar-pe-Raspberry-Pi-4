# Raport Sprint 2 — Echipa 5

> Responsabil: Project Manager (Panainte Bogdan-Dumitru) · Perioada: 25 noiembrie – 18 decembrie 2026
> **Ciornă la 14 decembrie.** Se finalizează pe 18–19 decembrie, după ultimele PR-uri din sprint.
> Sursa datelor: istoricul Git (toate branch-urile), issue-urile și PR-urile de pe GitHub, rularea testelor pe `main`.

## 1. Pe scurt

Obiectivul Sprint 2 era **MVP-ul complet**: cache cu mod offline, setări pentru widget-uri, PIN și pornire automată în kiosk. **Obiectivul nu a fost atins.**

| Obiectiv Sprint 2 | Stare la 14 dec. |
|---|---|
| Cache local + fallback offline (C3) | Parțial: `cache_manager.py` pe `main`; `scheduler.py` doar pe branch; nimic legat în aplicație |
| Configurarea widget-urilor din UI | Neînceput (FE-2) |
| Autentificare PIN (C4) | Neînceput (SEC) |
| Pornire automată în kiosk pe placa #2 (C1) | Neînceput (DEVOPS); placa neconfigurată |

**Problema tehnică principală:** `default_services()` din `src/backend/app.py` rulează încă doar pe mock-uri. Adaptoarele meteo și știri, clientul IMAP și cache-ul sunt pe `main`, testate, dar nelegate. Widget-urile Vreme și Știri afișează deci date demonstrative.

**Problema de echipă principală:** 4 din 11 membri nu au niciun commit de la începutul proiectului (DEVOPS, MAIL-2, FE-2, SEC).

## 2. Ce s-a livrat pe `main`

| PR | Ce conține | Autor | Issue |
|---|---|---|---|
| #34 | Cache SQLite: `cache_manager.py`, `ConfigStore`, TTL, telemetrie, fix-uri #44/#45 | CACHE (Andrei) | #24 |
| #35 | Raportul Sprint 1 | PM (Bogdan) | #6 |
| #36 | Contor automat de review-uri în issue-ul #7 | TL (Răzvan) | — |
| #37 | `DashboardGrid` 800×480 + `StatusBar` | FE-1 (Mihnea) | #13 |
| #38 | Interfața compilată servită pe același port cu API-ul | TL (Răzvan) | — |
| #39 | Curățarea textului HTML din știri | DATA-WN (Rareș) | — |
| #40 | `WidgetShell`, `useEnvelope`, eticheta de vârstă a datelor | FE-1 (Mihnea) | — |
| #41 | Conectorul IMAP/SSL și parserul de email, cu teste | MAIL-1 (Ioana) | #19 (de închis) |
| #42 | `WeatherWidget`: curent, orar, zilnic | FE-1 (Mihnea) | #14 |
| #43 | Planul de testare, testele de integrare API/offline, auditul tactil preliminar | QA (Sabin) | #26 |
| #49 | Configurarea din `.env` nu mai poate bloca `/api/health` (D-03) | TL (Răzvan) | #46 (de închis) |
| #50 | Starea „Fără date” la Vreme în specificație (D-04) | PM (Bogdan) | #47 |
| #51 | Testul QA pentru starea „Fără date” | QA (Sabin) | #47 |
| #52 | `NewsWidget` | FE-1 (Mihnea) | #15 (de închis) |

**Teste pe `main`: 252 trec, 1 sărit** (testul care așteaptă `scheduler.py`).

QA a deschis 5 defecte reale (#44–#48); 4 sunt închise, iar #46 e rezolvat de #49 și trebuie doar închis.

## 3. În lucru, neintegrat

| Rol | Ce există | Ce lipsește |
|---|---|---|
| CACHE (Andrei) | `scheduler.py` cu backoff, jitter, 429 și 362 de linii de teste, pe `feat/cache-scheduler` | Pull Request; legarea în `default_services()` |
| PM (Bogdan) | `scripts/report_generator.py` + 10 teste | Pull Request |

## 4. Ce nu a fost început

| Rol | Membru | Taskuri rămase | Impact |
|---|---|---|---|
| DEVOPS | Radu | placa #2 (#8), CI (#9), deploy (#10), `rpi_metrics.py` (#11), kiosk + systemd | Pică C1; nicio măsurătoare pe hardware; PR-uri fără CI |
| MAIL-2 | Mihai | Mock-Email (#20), `mail_service.py` (#21) | Blochează widget-ul de email |
| FE-2 | Ioan | `EmailWidget` (#16), `SettingsModal`, ecranul PIN, `PerformanceWidget` | Lipsesc 3 din 7 puncte de MVP |
| SEC | Adrian | `auth_manager.py`, `credential_store.py`, `security_model.md` | Pică C4 |

Toți patru au fost contactați pe 14 dec., cu termen de răspuns 16 dec. Redistribuirea pregătită e în `project_plan.md`, secțiunea 4.1.

## 5. Contribuții în sprint (25 nov. – 14 dec.)

Commit-uri proprii (fără merge-uri), pe `main` și pe branch-uri:

| Membru | Commit-uri în sprint | Total proiect | Review-uri (total) |
|---|---|---|---|
| Mihnea (FE-1) | 13 | 16 | — |
| Sabin (QA) | 6 | 6 | — |
| Andrei (CACHE) | 4 | 6 | — |
| Ioana (MAIL-1) | 3 | 3 | — |
| Răzvan (TL) | 3 | 7 | 25 (ținta de 15 atinsă) |
| Bogdan (PM) | 2 (+ `report_generator.py`) | 4 | 5 |
| Rareș (DATA-WN) | 1 | 7 | — |
| Radu, Mihai, Ioan, Adrian | 0 | 0 | 0 |

## 6. Ce a mers bine

- **FE-1 a livrat constant:** grid, bară de stare, Vreme și Știri, toate prin PR cu review.
- **QA a intrat în ritm:** plan de testare, 1049 de linii de teste de integrare, defecte reale găsite și închise.
- **Review-ul TL funcționează:** 25 de review-uri, iar contorul automat face contribuția vizibilă.
- **R1 închis:** emailul de student merge prin IMAP, deci demo-ul poate folosi sursa reală.

## 7. Ce nu a mers

- **Integrarea a rămas în urmă:** modulele sunt gata separat, dar aplicația rulează pe mock-uri.
- **Patru roluri fără activitate**, dintre care trei sunt pe drumul critic al MVP-ului (DEVOPS, MAIL-2, SEC).
- **CI-ul lipsește în continuare:** testele rulează doar manual.
- **Board-ul nu reflectă realitatea:** issue-uri rezolvate rămase deschise (#12, #15, #19, #46), issue-uri fără assignee (#8–#11), taskurile Sprint 2 fără issue.

## 8. Riscuri actualizate

Vezi `risk_register.md` (actualizat pe 14 dec.): R1 închis; R2 redeschis; R3, R6, R9 materializate cu scor 9; R15 nou (demo cu date false), R16 nou (contribuții invizibile la notare).

## 9. Ce urmează

Calendarul ajustat e în `project_plan.md`, secțiunea 4.1. Pe scurt:

1. **Până pe 18 dec.:** PR-ul pentru `scheduler.py`; integrarea adaptoarelor și a cache-ului în `default_services()`; placa #2 și CI-ul.
2. **Până pe 4 ian. (vacanța devine perioadă de lucru):** Mock-Email, `mail_service.py`, modulul SEC, `EmailWidget`, kiosk-ul.
3. **Până pe 9 ian.:** `SettingsModal`, ecranul PIN, `PerformanceWidget`, WebSocket; MVP complet pe placă.
4. **5–19 ian.:** măsurătorile din secțiunea 14 (`report_generator.py` pe testul de 60 min), repetiția demo-ului, video de backup.

**Măsuri de proces:**
- Taskurile neterminate din Sprint 2 se mută în milestone-ul Sprint 3, fiecare cu assignee.
- Fiecare task Sprint 2/3 care nu are issue primește unul pe 15 dec.
- Membrii fără răspuns până pe 16 dec. sunt anunțați coordonatorului, iar taskurile lor critice se redistribuie.
