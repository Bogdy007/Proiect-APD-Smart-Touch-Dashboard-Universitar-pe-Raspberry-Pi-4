# Registrul de riscuri — Echipa 5

> Responsabil: Project Manager · Actualizat la fiecare raport de sprint · Ultima actualizare: 19 decembrie 2026

**Scala:** Probabilitate (P) și Impact (I) de la 1 (mic) la 3 (mare). Scor = P × I. Riscurile cu scor ≥ 6 se discută la fiecare ședință săptămânală.

| ID | Risc | P | I | Scor | Prevenire / reacție | Responsabil | Stare |
|---|---|---|---|---|---|---|---|
| R1 | Emailul universitar nu permite acces IMAP/OAuth2 pentru aplicații terțe | 3 | 2 | 6 | MAIL-1 verifică până pe 10 nov. Dacă e blocat, modul Mock-Email devine sursa principală (permis explicit de cerință), iar conectorul real se demonstrează pe un cont de test autorizat | MAIL-1, MAIL-2 | **Închis** — verificat de MAIL-1: emailul de student merge prin IMAP; Mock rămâne rezervă (#18) |
| R2 | Rolul SEC rămâne neacoperit | 2 | 3 | 6 | Căutăm colegul neînscris / anunțăm coordonatorul. Dacă rămâne liber după 13 nov., taskurile se împart: `credential_store.py` + XSS email → MAIL-1, `auth_manager.py` + `security_model.md` → TL, ecranul PIN → FE-2, XSS RSS → DATA-WN | PM | **Materializat din nou** — rolul a fost preluat de Adrian, dar la 14 dec. are 0 commit-uri; redistribuire pe 16 dec. dacă nu răspunde |
| R3 | Placa #2 nu e configurată la timp; acces la ea doar în laborator | 3 | 3 | 9 | DEVOPS configurează placa în M0; tot codul rulează și pe laptop (mock-uri, backend local), iar pe placă se testează în sesiuni de laborator planificate | DEVOPS | **Atenuat parțial** — pe 16 dec. placa rulează aplicația (OS, Wi-Fi, touch, Chromium); lipsesc kiosk-ul și pornirea automată (#58) |
| R4 | Wi-Fi-ul din laborator are portal de autentificare care blochează placa | 2 | 3 | 6 | DEVOPS verifică în M0; alternative: cablu Ethernet sau hotspot de pe telefon pentru demo | DEVOPS | Deschis |
| R5 | Cardul microSD se corupe sau sistemul de pe placă se strică | 1 | 3 | 3 | Imagine de backup a cardului după configurare; `scripts/setup_kiosk.sh` reface totul dintr-o rulare | DEVOPS | Deschis |
| R6 | Modulele nu se integrează (formate diferite între adaptoare, cache și UI) | 3 | 3 | 9 | Contracte unice în `schemas.py` / `interfaces.py`; teste de contract; orice schimbare de schemă prin PR cu review TL | TL | **Materializat** — modulele livrate respectă contractele, dar niciunul nu e legat în `default_services()`; aplicația rulează pe mock-uri. Integrare până pe 18 dec. |
| R7 | Cache-ul și modul offline nu sunt gata pentru demo (criteriul C3) | 2 | 3 | 6 | CACHE începe din Sprint 1; QA testează deconectarea din Sprint 2; repetiția demo-ului include oprirea internetului | CACHE, QA | **Atenuat parțial** — `cache_manager.py` e pe `main`, `scheduler.py` doar pe branch; nimic integrat în aplicație |
| R8 | API-urile externe limitează cererile (HTTP 429) sau cad în timpul demo-ului | 2 | 2 | 4 | Interval minim de 30 s per widget, backoff exponențial, respectarea `Retry-After`; cache-ul acoperă căderile | DATA-WN, CACHE | Deschis |
| R9 | Un membru nu contribuie sau întârzie constant | 3 | 3 | 9 | Issues asignate nominal și vizibile pe board; blocajele > 2 zile ajung la PM; taskurile critice se redistribuie la timp | PM | **Materializat, critic** — MAIL-2, FE-2 și SEC fără niciun commit după termenul de 16 dec.; coordonatorul e anunțat și taskurile critice se redistribuie (plan v1.1, 4.1) |
| R10 | Secrete (PIN, parole, chei API) urcate în Git | 1 | 3 | 3 | `.env` în `.gitignore`, `.env.example` fără valori; review pe PR; verificare de secrete în CI | SEC, DEVOPS | Deschis — fără verificare de secrete în CI (CI lipsește) |
| R11 | UI-ul e lent pe RPi (> 150 ms) sau backend-ul are scurgeri de memorie | 2 | 2 | 4 | UI-ul citește doar din cache-ul local; apeluri asincrone; rulare de 60 min monitorizată în Sprint 3 | FE-1, FE-2, QA | Deschis |
| R12 | Vacanța de iarnă reduce ritmul înainte de Sprint 3 | 3 | 2 | 6 | MVP-ul complet până pe 18 dec.; perioada tampon doar pentru documentație și teste | PM | **Materializat** — MVP-ul nu e complet la 18 dec.; vacanța devine perioadă de lucru (plan v1.1) |
| R13 | Demo-ul eșuează live (rețea, placă, timp depășit) | 2 | 3 | 6 | Repetiție generală pe placă înainte de prezentare; video de backup de 2–3 minute; scenariu de ~12 min cronometrat | PM | Deschis |
| R14 | PR-uri integrate fără teste automate (CI lipsă) | 3 | 2 | 6 | DEVOPS adaugă `ci.yml` cu `pytest` + build frontend; până atunci recenzentul rulează testele local | DEVOPS, TL | **Materializat** — PR-urile apar cu „No checks” |
| R15 | Demo-ul arată date false: Vreme și Știri pe mock-uri | 3 | 3 | 9 | PR de integrare în `default_services()` până pe 18 dec.; QA verifică pe `main` că sursa din `meta` nu mai e `mock` | TL, CACHE, DATA-WN | **Închis** — PR #72 (16 dec.): vremea, știrile și cache-ul reale în `default_services()`; verificat pe placă |
| R16 | Contribuții invizibile la notare (email de commit nelegat de contul GitHub, issues fără assignee) | 2 | 2 | 4 | Fiecare verifică `git config user.email` pe GitHub; PM pune assignee pe fiecare issue | PM, toți | Deschis |
| R17 | Acces la placa #2 dependent de o singură persoană (parola userului `pi` o are doar DEVOPS) | 3 | 2 | 6 | Parola se transmite în privat PM-ului și QA; kiosk-ul cu pornire automată elimină pornirea manuală | DEVOPS, PM | Deschis |

## Istoric

| Data | Modificare |
|---|---|
| 5 nov. 2026 | Versiunea inițială; R6 atenuat după livrarea contractelor de date de către TL |
| 25 nov. 2026 | După Sprint 1: R1 deschis, R2 închis, R3 și R9 materializate, R14 adăugat (vezi `sprint_1_report.md`) |
| 14 dec. 2026 | R1 închis (IMAP merge); R2 redeschis; R3, R6, R9 materializate (scor 9); R12 crescut; R15 și R16 adăugate; R14 trecut în tabel |
| 19 dec. 2026 | Final Sprint 2: R15 închis (#72); R3 atenuat parțial (aplicația rulează pe placă); R9 critic (termen 16 dec. depășit); R12 materializat; R17 adăugat |
