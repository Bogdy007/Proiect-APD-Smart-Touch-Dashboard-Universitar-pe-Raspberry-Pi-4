"""Inbox demonstrativ. Sosirile sunt evaluate la refresh, fără thread separat."""
import logging
import os
import random
import time
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from src.adapters.mail_parser import truncate_preview
from src.backend.interfaces import SourceError
from src.backend.schemas import EmailDetail

# Expeditor, subiect, text, prioritate
_MESSAGES = [
    ("Secretariat", "Confirmare înscriere la examene", "Verificați până vineri disciplinele selectate în portalul studentului.", True),
    ("Prof. Ana Pop", "Consultații APD", "Ne vedem joi la ora 14 în sala D12 pentru întrebările despre proiect.", False),
    ("e-Learning", "Temă nouă la Sisteme de operare", "Încărcați raportul și sursele într-o singură arhivă până duminică.", False),
    ("Comisia de burse", "Dosare incomplete pentru burse", "Adeverințele lipsă se depun la ghișeul 2 până miercuri la prânz.", True),
    ("Biblioteca", "Prelungirea împrumutului", "Volumul de algoritmi poate fi prelungit online cu încă șapte zile.", False),
    ("Prof. Dan Luca", "Schimbare sală examen", "Examenul de rețele se mută în aula B. Ora de începere rămâne 9.", True),
    ("Secretariat", "Eliberare adeverințe", "Adeverințele solicitate luni sunt disponibile între orele 10 și 13.", False),
    ("Erasmus", "Mobilități în Portugalia", "Vino marți la întâlnirea cu studenții întorși din Porto.", False),
    ("e-Learning", "Rezultate laborator 4", "Punctajele și observațiile individuale sunt disponibile în catalog.", False),
    ("Cămine", "Confirmarea locului de cazare", "Confirmați locul din căminul 8 înainte de încheierea etapei a doua.", True),
    ("Prof. Ana Pop", "Demonstrație pe Raspberry Pi", "Aduceți placa și alimentatorul pentru testarea modului offline.", False),
    ("Comisia de burse", "Liste provizorii de merit", "Clasamentul pe ani de studiu este afișat la avizierul facultății.", False),
    ("Decanat", "Întâlnire cu șefii de grupă", "Trimiteți propunerile pentru orar înainte de ședința de luni.", False),
    ("Centru IT", "Mentenanță platformă", "Sâmbătă între 8 și 10 accesul la portal va fi întrerupt.", True),
    ("Biblioteca", "Acces la reviste științifice", "Atelierul de căutare bibliografică începe la ora 16 în sala de lectură.", False),
    ("Prof. Dan Luca", "Recuperări la rețele", "Ultima recuperare pentru laboratorul de rutare are loc vineri în C5.", False),
    ("Practică", "Convenții de practică", "Depuneți convenția semnată de companie în două exemplare.", True),
    ("e-Learning", "Test de antrenament", "Puteți relua testul de baze de date de trei ori înainte de colocviu.", False),
    ("Secretariat", "Vizarea carnetelor", "Reprezentanții grupelor pot aduce carnetele începând de luni.", False),
    ("Erasmus", "Test de limbă engleză", "Testarea candidaților începe miercuri la ora 12 în corpul A.", False),
    ("Decanat", "Sesiune de comunicări", "Înscrierile cu rezumatul lucrării sunt deschise încă două săptămâni.", False),
    ("Cămine", "Citire contoare", "Administratorul va trece joi dimineață pe etajele 2 și 3.", False),
    ("Prof. Ana Pop", "Predare proiect APD", "Includeți în raport măsurătorile de latență și utilizarea memoriei.", True),
    ("Comisia de burse", "Calendar contestații", "Contestațiile se înregistrează în primele două zile lucrătoare după afișare.", False),
    ("Centru IT", "Acces Wi-Fi în campus", "Ghidul pentru conectarea la rețeaua universității a fost actualizat.", False),
    ("Practică", "Stagii de vară", "Partenerii facultății prezintă locurile disponibile joi în amfiteatru.", False),
    ("Biblioteca", "Program în sesiune", "Sala de lectură va rămâne deschisă până la ora 22 în timpul săptămânii.", False),
    ("Secretariat", "Termen pentru opționale", "Completați formularul cu cele trei preferințe până mâine la ora 18.", True),
    ("e-Learning", "Materiale pentru seminar", "Setul de exerciții despre procese și fire de execuție este disponibil.", False),
    ("Decanat", "Evaluarea cursurilor", "Chestionarele anonime pot fi completate din contul de student.", False),
]


def _message(index, uid, received, read=False):
    sender, subject, body, priority = _MESSAGES[index]
    account = sender.lower().replace(".", "").replace(" ", ".").replace("ă", "a")
    return EmailDetail(
        id=uid, sender_name=sender, sender_address=f"{account}@campus.example",
        subject=subject, preview=truncate_preview(body), received_at=received,
        is_read=read, is_priority=priority,
    )


# Scenarii QA. Pentru 429 transmitem cache-ului și Retry-After în secunde.
_ERRORS = {
    "timeout": ("Timeout", None),
    "auth": ("Autentificare eșuată", None),
    "http500": ("HTTP 500", None),
    "http429": ("HTTP 429", 120),
}


def _configured_error_kind() -> str:
    kind = os.getenv("MAIL_MOCK_ERROR_KIND", "").split("#", 1)[0].strip().lower() or "random"
    if kind != "random" and kind not in _ERRORS:
        logging.getLogger(__name__).warning(
            "MAIL_MOCK_ERROR_KIND=%r invalid. Se folosește random.", kind
        )
        return "random"
    return kind


def _configured_error_rate() -> float:
    raw = os.getenv("MAIL_MOCK_ERROR_RATE", "").split("#", 1)[0].strip()
    if not raw:
        return 0.0
    try:
        rate = float(raw)
    except ValueError:
        rate = float("nan")
    if 0 <= rate <= 1:
        return rate
    logging.getLogger(__name__).warning(
        "MAIL_MOCK_ERROR_RATE=%r invalid (interval permis 0–1). Se folosește 0.", raw
    )
    return 0.0


class MockMailProvider:
    mode = "mock"

    def __init__(self, error_rate: float | None = None):
        if error_rate is None:
            error_rate = _configured_error_rate()
        if not 0 <= error_rate <= 1:
            raise ValueError("MAIL_MOCK_ERROR_RATE trebuie să fie între 0 și 1")
        self.error_rate = error_rate
        self.error_kind = _configured_error_kind()
        now = datetime.now(timezone.utc)
        self._items = [
            _message(i, f"mock-{i + 1}", now - timedelta(hours=i * 3), i % 3 == 1)
            for i in range(len(_MESSAGES))
        ]
        self._next = time.monotonic() + random.uniform(120, 600)

    async def fetch_inbox(self, limit: int = 50) -> list[EmailDetail]:
        if random.random() < self.error_rate:
            kind = self.error_kind
            if kind == "random":
                kind = random.choice(tuple(_ERRORS))
            reason, retry_after = _ERRORS[kind]
            raise SourceError("email", reason, retry_after_s=retry_after)
        now = time.monotonic()
        if now >= self._next:
            index = random.randrange(len(_MESSAGES))
            item = _message(index, f"mock-{uuid4().hex}", datetime.now(timezone.utc))
            self._items.insert(0, item)
            del self._items[100:]
            self._next = now + random.uniform(120, 600)
        return [item.model_copy() for item in self._items[:max(0, limit)]]
