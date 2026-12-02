"""Author names and Scholar links provided by the Dropen3 software team.

The ordered mapping is supplied by the authors; no email addresses are invented.
"""
from __future__ import annotations

import webbrowser

# The supplied Google Scholar URLs are contact/research profile links, not email addresses.
AUTHOR_CONTACTS = (
    {
        "name": "Lucas Luís Bergonzi Barcellos",
        "scholar_id": "OMF-hA4AAAAJ",
        "url": "https://scholar.google.com.br/citations?hl=pt-BR&user=OMF-hA4AAAAJ",
    },
    {
        "name": "Diego Luan Ferreira da Silva",
        "scholar_id": "z2PY9TkAAAAJ",
        "url": "https://scholar.google.com.br/citations?user=z2PY9TkAAAAJ&hl=pt-BR",
    },
    {
        "name": "Daniel Eduardo Weibel",
        "scholar_id": "y08irZwAAAAJ",
        "url": "https://scholar.google.com.br/citations?hl=pt-BR&user=y08irZwAAAAJ",
    },
    {
        "name": "Carlo Antonini",
        "scholar_id": "2CKjmrcAAAAJ",
        "url": "https://scholar.google.com/citations?user=2CKjmrcAAAAJ&hl=pt-BR",
    },
    {
        "name": "Marcos José Leite Santos",
        "scholar_id": "Z51c0i0AAAAJ",
        "url": "https://scholar.google.com/citations?user=Z51c0i0AAAAJ&hl=pt-BR",
    },
)


def open_author_profile(url: str, *, opener=None) -> bool:
    """Open only a configured Scholar URL in the system browser."""
    if url not in {author["url"] for author in AUTHOR_CONTACTS}:
        raise ValueError("Unrecognized author profile URL")
    if opener is None:
        opener = webbrowser.open_new_tab
    return bool(opener(url))
