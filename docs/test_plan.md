# Planul de testare — Smart Touch Dashboard

> Responsabil: QA (Neculcea Sabin) · Versiune 1.1 · 2 decembrie 2026
> Pornește de la scenariile T-01…T-24 din [`widget_specifications.md`](widget_specifications.md) (secțiunea 9), de la criteriile C1–C4 și de la secțiunea 14 din cerință.
> Testele automate sunt în [`tests/test_api_and_offline.py`](../tests/test_api_and_offline.py). Rezultatele măsurătorilor intră în `docs/performance_and_qa_report.md` (Sprint 3).

## 1. Ce verificăm

Planul răspunde la patru întrebări, câte una pentru fiecare criteriu de acceptare:

| Criteriu | Întrebarea | Unde se verifică |
|---|---|---|
| C1 | Pornește singur pe placa #2 și se poate folosi doar prin atingere? | manual, pe placă |
| C2 | Emailul, vremea și știrile ajung corect de la sursă până pe ecran? | automat (API) + manual (ecran) |
| C3 | Fără internet, dashboard-ul merge mai departe din cache și arată vârsta datelor? | automat (defecte injectate) + manual (cablu scos) |
| C4 | PIN-ul protejează datele private, secretele nu sunt în Git, avem măsurătorile? | automat + măsurători Sprint 3 |

Nu intră în plan: testele unitare ale fiecărui modul (le scrie autorul modulului, ex. `test_weather_adapter.py`, `test_cache_manager.py`), testele de încărcare cu mulți utilizatori (dashboard-ul are un singur ecran) și conectorul IMAP pe contul universitar real (depinde de răspunsul MAIL-1 la Î2; până atunci demo-ul merge pe Mock).

## 2. Niveluri de testare

| Nivel | Ce prinde | Cine | Unde rulează |
|---|---|---|---|
| Unitar | logica unui singur modul (parsare, TTL, filtre) | autorul modulului | `pytest`, la fiecare PR |
| Contract API | fiecare rută întoarce modelul din `schemas.py`; erorile au formatul `ErrorResponse`; rutele private cer PIN | QA | `pytest`, la fiecare PR |
| Integrare (lanț) | adaptor real → cache SQLite → API, cu sursele forțate pe timeout / 500 / 429 | QA | `pytest`, fără internet |
| Sistem | aplicația întreagă pe placa #2, cu touchscreen și rețea reală | QA + DEVOPS | manual, în laborator |
| Acceptare | C1–C4 în scenariul de demo | toată echipa | repetiția generală |

## 3. Cum rulez testele

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest                         # toată suita
pytest tests/test_api_and_offline.py -ra               # doar testele QA, cu motivul celor sărite
pytest -m offline              # doar scenariile de cădere a rețelei (T-14, T-15, T-16)
pytest -m chain                # lanțul complet adaptor -> cache -> API
```

`pytest.ini` din rădăcină fixează folderul `tests`, adaugă rădăcina repo-ului în `PYTHONPATH` și declară markerii `offline` și `chain`.

Testele nu folosesc internetul. Testele de lanț se sar singure (cu motivul afișat de `-ra`) cât timp modulul de care depind nu e în `main`:

| Teste | Așteaptă |
|---|---|
| `test_t14_scheduler_honours_retry_after_and_resyncs` | `src/cache/scheduler.py` (CACHE) |
| `test_chain_t20_email_html_reaches_api_as_plain_text` | `src/adapters/mail_parser.py` (MAIL-1, PR #41) |

Când un modul intră în `main`, testele lui pornesc fără nicio modificare în fișierul de teste. Constructorii modulului CACHE sunt folosiți într-un singur loc (`_build_stack`), deci dacă se schimbă semnătura, se corectează acolo.

## 4. Cum provocăm defectele

**În testele automate** nu oprim rețeaua, ci înlocuim serverul extern:

- Vremea și știrile folosesc adaptoarele reale (`OpenMeteoWeatherAdapter`, `RssNewsAdapter`) cu un `httpx.MockTransport`. Serverul fals răspunde, după caz, cu date valide în formatul Open-Meteo / RSS 2.0, cu `ReadTimeout`, cu HTTP 500, cu HTTP 429 + `Retry-After: 120` sau nu răspunde 2 secunde („hang”).
- Emailul folosește un `MailProvider` fals în modul `mock`, care ridică `SourceError` cu aceleași trei defecte, așa cum va face Mock-Email de la MAIL-2.
- Cache-ul, configurarea și API-ul sunt cele reale (SQLite într-un folder temporar, `create_app` cu serviciile injectate).

**Pe placa #2:**

| Defect | Cum îl provocăm |
|---|---|
| fără internet | scoatem cablul Ethernet / `sudo nmcli radio wifi off`; revenire cu `sudo nmcli radio wifi on` |
| DNS căzut | `sudo resolvectl dns wlan0 192.0.2.1` (adresă care nu răspunde), apoi `sudo resolvectl revert wlan0` |
| sursă externă lentă sau blocată | regulă temporară `sudo iptables -A OUTPUT -d api.open-meteo.com -j DROP`, ștearsă după test cu `-D` |
| eroare HTTP 500 / 429 | doar în testele automate (nu putem forța serverele reale) |

## 5. Matricea de trasabilitate

Starea la 2 decembrie 2026. „Auto” înseamnă că rezultatul e verificat de `pytest` la fiecare PR.

| ID | Scenariu | Criteriu | Cum se testează | Teste automate | Stare |
|---|---|---|---|---|---|
| T-01 | Pornire automată | C1 | manual, cronometrat (§6.1) | — | Sprint 3, după kiosk (DEVOPS) |
| T-02 | Doar touchscreen | C1 | manual (§6.2) | — | Sprint 2–3, pe placă |
| T-03 | Listă email | C2 | auto + manual | `test_t03_email_list_fields_order_and_unread_badge`, `test_chain_t03_t06_email_from_provider_marked_mock` | Auto ✔ |
| T-04 | Filtre email | C2 | auto | `test_t04_email_filters`, `test_t04_email_limit` | Auto ✔ |
| T-05 | Previzualizare cu PIN | C2, C4 | auto + manual | `test_t05_preview_requires_pin_then_marks_read`, `test_t05_offline_preview_still_needs_pin_and_works` | Auto ✔; ecranul PIN manual |
| T-06 | Comutare real / mock | C2 | auto | `test_t06_health_reports_mail_mode`, `test_chain_t03_t06_email_from_provider_marked_mock` | Auto ✔ (modul `real` complet după MAIL-1/MAIL-2) |
| T-07 | Vreme | C2 | auto + manual | `test_t07_weather_for_configured_location`, `test_chain_t07_weather_from_real_adapter` | Auto ✔ |
| T-08 | Știri | C2 | auto | `test_t08_news_sorted_unique_and_filtered_by_source`, `test_t08_disabled_source_disappears_from_news`, `test_chain_t08_news_merged_sorted_and_deduplicated` | Auto ✔ |
| T-09 | Adăugare sursă RSS | C2 | auto (API) + manual (UI) | `test_t09_t10_new_rss_source_validated_and_fetched` | Auto ✔; UI după SettingsModal (FE-2) |
| T-10 | URL RSS invalid | — | auto | `test_t10_invalid_rss_source_is_rejected_and_not_saved`, `test_t09_t10_new_rss_source_validated_and_fetched` | Auto ✔ |
| T-11 | Configurare widget-uri | — | auto (API + repornire) + manual | `test_t11_widget_config_change_is_applied`, `test_t11_widget_config_persists_after_restart` | Auto ✔; layout-ul pe ecran manual |
| T-12 | Interval de refresh | — | auto (limite) + manual (telemetrie) | `test_t12_refresh_interval_limits` | Auto ✔ limite; ritmul real pe placă |
| T-13 | Mod offline | C3 | manual (§6.3) | sursele căzute sunt acoperite de T-16 | Sprint 3, pe placă |
| T-14 | Revenire online | C3 | auto + manual | `test_t14_recovery_after_outage`, `test_t14_scheduler_honours_retry_after_and_resyncs` | Auto ✔; testul de scheduler așteaptă `scheduler.py` |
| T-15 | Prima pornire fără internet | C3 | auto | `test_t15_first_boot_offline_returns_empty_stale_data`, `test_t15_first_boot_with_hanging_source_answers_immediately` | Auto ✔; widget-ul Vreme nu respectă încă spec. 4.1 (D-05) |
| T-16 | Sursă externă căzută | C3 | auto | `test_t16_failing_source_serves_cache_with_age` (3 surse × timeout/500/429), `test_t16_age_keeps_growing_while_source_is_down`, `test_t16_down_source_is_not_called_on_every_read`, `test_t16_failures_are_visible_in_telemetry` | Auto ✔ |
| T-17 | PIN greșit și blocare | C4 | auto + manual | `test_t17_wrong_pin_counts_attempts_then_locks_out`, `test_t17_malformed_pin_is_rejected` | Auto ✔ (pe MockAuthService; se reia pe `auth_manager.py`) |
| T-18 | Blocare automată | C4 | auto (blocare manuală) + manual (inactivitate) | `test_t18_manual_lock_broadcasts_auth_locked`, `test_lock_returns_204_and_closes_session` | Auto ✔; inactivitatea manual |
| T-19 | Fără secrete în Git | C4 | auto | `test_t19_env_file_is_not_committed_and_example_has_no_secrets`, `test_t19_no_secrets_in_tracked_files` | Auto ✔ (verificarea din CI rămâne la DEVOPS/SEC) |
| T-20 | Conținut periculos | C4 | auto | `test_chain_t20_rss_html_reaches_api_as_plain_text`, `test_chain_t20_email_html_reaches_api_as_plain_text` | RSS ✔; email după PR #41 |
| T-21 | Panou Sistem | C4 | manual (§6.5) | contractul `/api/system/*` în `test_route_returns_contract_schema` | Sprint 3, după `rpi_metrics.py` |
| T-22 | Latență sursă vs. cache | C4 | script (§8.1) | — | Sprint 3 |
| T-23 | Răspuns la atingere | — | manual (§8.3) | — | Sprint 3 |
| T-24 | Rulare de durată | — | manual (§8.2) | — | Sprint 3 |

Pe lângă scenarii, `test_route_returns_contract_schema` și `test_errors_use_error_response` verifică schema pentru fiecare rută din `app.py`, iar `test_every_api_route_is_covered` pică dacă cineva adaugă o rută nouă fără test de schemă.

## 6. Proceduri manuale pe placa #2

La fiecare rulare manuală notăm: data, commit-ul (`git rev-parse --short HEAD`), modul email (`MAIL_MODE`), rețeaua (Wi-Fi / cablu) și rezultatul (trecut / picat + captură sau video). Rezultatele intră în `docs/performance_and_qa_report.md`.

### 6.1 T-01 — pornire automată

1. Placa oprită complet, cablul de alimentare scos.
2. Pornim cronometrul (sau filmăm) în momentul alimentării.
3. Notăm: apariția desktopului / a ecranului negru, apariția dashboard-ului, momentul în care toate cele trei widget-uri au date.
4. Verificăm: fără bară de browser, fără dialoguri, fără tastatură sau mouse conectate.
5. Repetăm de 3 ori; raportăm media și maximul. `systemd-analyze` dă separat timpul de boot al sistemului.

### 6.2 T-02 — doar touchscreen

Cu tastatura și mouse-ul deconectate, parcurgem în ordine: filtrele de email, deschiderea unui email (cu PIN), derularea prognozei orare, filtrul pe sursă la știri, deschiderea unei știri, setările (activare / dezactivare widget, ▲/▼, interval), adăugarea unei surse RSS cu tastatura virtuală, blocarea din lacăt. Orice acțiune care cere tastatură fizică, dublu-clic sau click dreapta e defect.

### 6.3 T-13 și T-14 — rețeaua cade și revine

1. Dashboard-ul rulează cel puțin 15 minute cu rețea, ca toate sursele să aibă date în cache.
2. Pornim cronometrul și scoatem cablul / oprim Wi-Fi-ul.
3. Notăm după cât timp bara de stare trece pe „Offline” (metricile se trimit la 5 s, deci ne așteptăm la cel mult ~10 s).
4. Verificăm pe fiecare widget insigna „Offline · acum X min” și faptul că X crește. Verificăm explicit dacă insigna apare fără să atingem nimic: widget-urile nu fac polling, iar `data_updated` vine doar la actualizări reușite, deci aici se poate ascunde un defect FE-1 / CACHE.
5. Cât timp e offline: deschidem un email (cu PIN), o știre, setările. Totul trebuie să răspundă; niciun mesaj tehnic pe ecran.
6. Reconectăm rețeaua; notăm după cât timp revine „Online” și după cât timp dispar insignele Offline (datele proaspete).

### 6.4 T-18 — blocare la inactivitate

Setăm `auto_lock_minutes = 1`, deblocăm, deschidem un email și nu atingem ecranul. După ~1 minut previzualizarea trebuie să se închidă și lacătul să apară închis. Repetăm cu panoul de setări deschis.

### 6.5 T-21 — panoul Sistem

Pe placă, în paralel cu dashboard-ul, rulăm prin SSH `watch -n 5 vcgencmd measure_temp` și `htop`. Timp de 5 minute comparăm temperatura, CPU și RAM afișate cu cele din terminal; diferența acceptată: ±2 °C, ±10 puncte procentuale la CPU, ±50 MB la RAM.

## 7. Auditul tactil (Sprint 2)

Se face pe placa #2, la rezoluția reală a touchscreen-ului, și pe laptop în Chromium cu fereastra setată la aceeași rezoluție (DevTools → Device toolbar).

| Verificare | Prag (spec. 1.1) | Cum măsurăm |
|---|---|---|
| Țintă de atingere | ≥ 44 × 44 px (tastele PIN ≥ 64 × 64 px) | scriptul de mai jos, în consola DevTools |
| Spațiu între ținte | ≥ 8 px | DevTools → inspectare, marginile elementelor vecine |
| Mărimea textului | text ≥ 16 px, titluri de widget ≥ 20 px | DevTools → Computed → `font-size` |
| Contrast | ≥ 4.5 : 1 în ambele teme | Lighthouse → Accessibility sau extensia axe DevTools |
| Lizibilitate de la distanță | ora, temperatura și titlurile se citesc de la ~1,5 m | 3 colegi, fiecare notează ce nu poate citi |
| Fără hover / dublu-clic | nicio informație disponibilă doar la hover | parcurgere manuală (T-02) |

Scriptul listează elementele atingibile mai mici de 44 × 44 px:

```js
[...document.querySelectorAll('button, a, input, select, textarea, [role="button"], [role="tab"], [tabindex]')]
  .map(el => ({ el, r: el.getBoundingClientRect() }))
  .filter(({ r }) => r.width > 0 && (r.width < 44 || r.height < 44))
  .forEach(({ el, r }) => console.log(`${Math.round(r.width)}×${Math.round(r.height)}`, el));
```

Fiecare problemă devine un issue pentru FE-1 sau FE-2 (vezi §10), cu captura de ecran și elementul.

## 8. Măsurătorile din Sprint 3 (secțiunea 14)

### 8.1 T-22 — latența sursei vs. cache (≥ 50 de cereri pe sursă)

Telemetria CACHE salvează fiecare `source_fetch` și `cache_read` cu latența lor; `scripts/report_generator.py` (PM) le transformă în medie, p95, min/max. Ca să avem cel puțin 50 de achiziții reale pe fiecare sursă, forțăm refresh-uri la interval mai mare decât limita de refresh manual (5 s) și citim de 50 de ori din cache:

```bash
for w in weather news email; do
  for i in $(seq 50); do curl -s -o /dev/null -X POST http://127.0.0.1:8000/api/refresh/$w; sleep 6; done
  for i in $(seq 50); do curl -s -o /dev/null -w "$w,%{time_total}\n" http://127.0.0.1:8000/api/$w; done >> qa_cache_latency.csv
done
```

În raport intră un tabel pe sursă (live vs. cache: medie, p95, min, max, n) și un grafic cu cele două distribuții.

### 8.2 T-24 — rulare de 60 de minute

Dashboard-ul rulează în kiosk; prin SSH înregistrăm la 10 s temperatura, încărcarea CPU, RAM-ul total folosit și memoria proceselor backend + Chromium:

```bash
echo "ts,temp_c,cpu_pct,ram_used_mb,backend_mb,chromium_mb" > qa_run_60min.csv
for i in $(seq 360); do
  echo "$(date +%s),$(vcgencmd measure_temp | grep -o '[0-9.]*'),$(top -bn1 | awk '/Cpu\(s\)/{print 100-$8}'),$(free -m | awk '/Mem/{print $3}'),$(ps -o rss= -p "$(pgrep -d, -f 'uvicorn src.backend.app')" | awk '{s+=$1} END {print s/1024}'),$(ps -o rss= -C chromium,chromium-browser | awk '{s+=$1} END {print s/1024}')" >> qa_run_60min.csv
  sleep 10
done
```

Criterii: memoria backend-ului și a Chromium nu crește constant (pantă aproape zero în ultimele 30 de minute), temperatura se stabilizează sub 75 °C, nicio repornire a serviciului (`journalctl -u <serviciu>`). În raport: grafic temperatură / CPU / RAM în timp.

### 8.3 T-23 — răspunsul vizual la atingere

Filmăm ecranul cu telefonul la 240 de cadre pe secundă (un cadru ≈ 4,2 ms) și numărăm cadrele dintre contactul degetului și prima schimbare vizibilă (stare apăsată, deschiderea panoului). Măsurăm 20 de atingeri pe fiecare tip de element: filă de filtru, rând de email, rând de știre, buton de setări, tastă PIN. Raportăm mediana și maximul; ținta e sub 150 ms. Pe laptop putem verifica în plus cu DevTools → Performance (Interaction to Next Paint).

## 9. Criterii de intrare și de ieșire

**Un PR poate intra în `main`** doar cu toate testele verzi local (și în CI, când DEVOPS termină `ci.yml`). Testele sărite sunt permise doar cu motivul „modulul X nu e încă în main”.

**Sprintul 2 se închide** când T-03…T-12, T-14…T-17, T-19 și T-20 trec automat pe `main`, iar auditul tactil are toate problemele trecute în issue-uri.

**Proiectul e gata de demo** când C1–C4 trec în repetiția generală pe placa #2, nu există defecte deschise de severitate critică sau majoră și raportul de performanță are toate tabelele din §8.

## 10. Raportarea defectelor

Fiecare defect găsit devine un GitHub Issue:

- titlul: `[T-xx] descriere scurtă`, ex. `[T-15] GET /api/weather așteaptă timeout-ul sursei pe cache gol`;
- etichetele `bug`, rolul responsabil (`cache`, `fe-1` …) și severitatea: `critic` (cade un criteriu C1–C4 sau aplicația se oprește), `major` (funcție din MVP greșită), `minor` (cosmetic);
- corpul: pașii de reproducere, rezultatul așteptat (din spec), rezultatul obținut, commit-ul și, dacă există, testul care pică;
- asignat autorului modulului; QA închide issue-ul după ce testul trece pe `main`.

## 11. Rezultatul primei rulări (2 decembrie 2026)

Pe `main` (`a3a13fb`): 61 de teste trec, 30 se sar pentru că modulul CACHE nu e încă integrat. Am rulat apoi aceleași teste pe `main` + ramura `feat/cache-scheduler` (PR #34 și scheduler-ul) + ramura `feature/mail1-imap-parser` (PR #41): 87 trec și 4 pică. Cele 4 eșecuri corespund exact celor două probleme cerute de TL în review-ul PR #34. Am verificat și invers: cu remedierile propuse de TL aplicate local (fără commit), toate testele QA trec.

| ID | Defect | Scenariu | Responsabil | Severitate |
|---|---|---|---|---|
| D-01 ([#44](https://github.com/Bogdy007/Proiect-APD-Smart-Touch-Dashboard-Universitar-pe-Raspberry-Pi-4/issues/44)) | La cache gol, `GET /api/weather`, `/api/news` și `/api/email` așteaptă răspunsul sursei. Cu o sursă care nu răspunde, prima pornire fără internet blochează fiecare cerere până la timeout (2 s în test, 10 s cu adaptorul real). Testul: `test_t15_first_boot_with_hanging_source_answers_immediately` (3 cazuri). | T-15, C3 | CACHE (PR #34, punctul 1 din review-ul TL) | critic |
| D-02 ([#45](https://github.com/Bogdy007/Proiect-APD-Smart-Touch-Dashboard-Universitar-pe-Raspberry-Pi-4/issues/45)) | Cu sursa căzută, fiecare citire a ecranului pornește o nouă încercare spre sursă, limitată doar de pragul de refresh manual, nu de backoff. Testul: `test_t16_down_source_is_not_called_on_every_read`. | T-16 | CACHE (PR #34, punctul 2 din review-ul TL) | major |
| D-03 ([#46](https://github.com/Bogdy007/Proiect-APD-Smart-Touch-Dashboard-Universitar-pe-Raspberry-Pi-4/issues/46)) | `.env.example` are comentarii pe aceeași linie cu valoarea (`MAIL_MODE=mock            # mock \| real`, `WEATHER_LAT=45.6427       # Brașov`). Un încărcător care nu le elimină (de exemplu `EnvironmentFile` din systemd) pune comentariul în valoare: cu `MAIL_MODE` invalid, `/api/health` întoarce 500 (reprodus), iar cu `WEATHER_LAT` invalid `SQLiteConfigStore` nu mai pornește (`float()` pe text). Propunere: comentariile pe rânduri separate și `MAIL_MODE` validat la pornire, cu mesaj clar. | C1, C3 | DEVOPS + TL | major |
| A-01 ([#48](https://github.com/Bogdy007/Proiect-APD-Smart-Touch-Dashboard-Universitar-pe-Raspberry-Pi-4/issues/48)) | Insigna „Mock” din bara de stare are contrast 3,16 : 1 (`#cf0000` pe `#320404`), sub pragul de 4,5 : 1. Găsit la auditul preliminar pe laptop, detalii în [`performance_and_qa_report.md`, §7.1](performance_and_qa_report.md#71-audit-preliminar-pe-laptop-2-dec-2026). | spec. 1.1 | FE-1 | minor |
| D-04 ([#47](https://github.com/Bogdy007/Proiect-APD-Smart-Touch-Dashboard-Universitar-pe-Raspberry-Pi-4/issues/47)) | La prima pornire fără internet, `/api/weather` întoarce o vreme de rezervă cu 0 °C și `condition = unknown`, iar spec. 1.2 definește starea „Fără date” doar prin `items = []`. Dacă FE-1 nu verifică `is_stale` împreună cu prognoza goală, pe ecran apare „0°” în loc de „Date indisponibile”. Propunere: PM precizează în spec. cum se recunoaște starea „Fără date” la vreme. | T-15 | PM + FE-1 | minor |

### 11.1 Reluarea după integrarea cache-ului (2 decembrie 2026)

Pe `main` (`62439ed`, cu PR #34, #42 și #49): **243 de teste trec, 2 se sar** (scheduler-ul și parserul de email nu sunt încă în `main`). Starea defectelor:

| ID | Stare | Cum s-a verificat |
|---|---|---|
| D-01, D-02 | rezolvate în [#34](https://github.com/Bogdy007/Proiect-APD-Smart-Touch-Dashboard-Universitar-pe-Raspberry-Pi-4/pull/34) | `test_t15_first_boot_with_hanging_source_answers_immediately` și `test_t16_down_source_is_not_called_on_every_read` trec |
| D-03 | rezolvat parțial în [#49](https://github.com/Bogdy007/Proiect-APD-Smart-Touch-Dashboard-Universitar-pe-Raspberry-Pi-4/pull/49) | cu `MAIL_MODE=mock  # mock \| real`, `/api/health` răspunde 200. Rămâne `WEATHER_LAT` / `WEATHER_LON`: o valoare invalidă oprește în continuare `SQLiteConfigStore` cu `ValueError` (CACHE) |
| D-04 | regula e scrisă în spec. 4.1 ([#50](https://github.com/Bogdy007/Proiect-APD-Smart-Touch-Dashboard-Universitar-pe-Raspberry-Pi-4/pull/50)) | `test_t15_first_boot_offline_returns_empty_stale_data` verifică valoarea de rezervă; pe ecran nu apare „0°” |
| A-01 | rezolvat în [#42](https://github.com/Bogdy007/Proiect-APD-Smart-Touch-Dashboard-Universitar-pe-Raspberry-Pi-4/pull/42) | insigna „Mock” are 5,14 : 1 (axe-core) |
| D-05 (nou, minor, FE-1) | deschis | `WeatherWidget` recunoaște starea „Fără date” după `condition = unknown`, nu după `hourly` și `daily` goale. Urmări: (1) la cache gol nu apare numele locației, cerut de spec. 4.1; (2) date reale din cache, dar cu un cod meteo necunoscut, sunt ascunse când sursa e căzută |

## 12. Calendar QA

| Când | Ce |
|---|---|
| Sprint 2 (până pe 18 dec.) | testele de contract și de lanț pe `main` ✔; auditul preliminar pe laptop ✔; issue-urile pentru defecte ✔; reluarea testelor după fiecare modul integrat (CACHE, MAIL-1, MAIL-2, SEC, `rpi_metrics.py`); auditul tactil pe placa #2, după ce intră widget-urile Email, Știri, Sistem, setările și PIN-ul |
| Vacanță (19 dec. – 4 ian.) | rezultatele din Sprint 2 trecute în [`performance_and_qa_report.md`](performance_and_qa_report.md) (scheletul există deja) |
| Sprint 3 (5–19 ian.) | T-01, T-13, T-21–T-24 pe placă; tabelele și graficele din raport; testele de deconectare în repetiția generală |

## Istoric

| Data | Versiune | Modificare |
|---|---|---|
| 2 dec. 2026 | 1.0 | Prima versiune: strategie, trasabilitate T-01…T-24, proceduri pe placă, primele defecte |
| 2 dec. 2026 | 1.1 | Starea „Fără date” la Vreme (spec. 4.1), rezultatele după integrarea cache-ului, D-05 |
