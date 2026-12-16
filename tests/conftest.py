"""Testele rulează implicit pe mock-uri: fără internet și fără să scrie în data/.

Se setează înainte de importuri, pentru că `src.backend.app` creează aplicația
la import. Testele pentru modulele reale pun explicit DATA_MODE=real
(vezi test_real_services.py).
"""

import os

os.environ["DATA_MODE"] = "mock"
