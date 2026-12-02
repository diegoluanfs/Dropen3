# Authors & Contact — Informations & Guidelines (Dropen3 v1.3)

This incremental update adds the **Authors & Contact** tab alongside the three
existing help tabs. Each of the five entries opens its supplied Google Scholar
profile in the system browser. Google Scholar links are academic profiles,
**not email addresses**.

The software authors provided the authoritative order and one-to-one profile
association for the five entries:

| Order | Author | Google Scholar user ID |
| --- | --- | --- |
| 1 | Lucas Luís Bergonzi Barcellos | `OMF-hA4AAAAJ` |
| 2 | Diego Luan Ferreira da Silva | `z2PY9TkAAAAJ` |
| 3 | Daniel Eduardo Weibel | `y08irZwAAAAJ` |
| 4 | Carlo Antonini | `2CKjmrcAAAAJ` |
| 5 | Marcos José Leite Santos | `Z51c0i0AAAAJ` |

These name-to-link assignments are explicitly supplied by the software team;
they are not independent Google Scholar verification. No affiliation, role,
email address, or direct contact information is invented.

The original Guidelines text, scientific methods, player controls, and
Dropen3 native child-window icon are unchanged.

## Included files

- `dropen3/ui/layout.py`: add tab and link buttons
- `dropen3/ui/author_contacts.py`: centralized list of profiles and safe opener
- `docs/interaction_changes.json`: update audited method hash
- `docs/AUTHORS_CONTACT_GUIDELINES_V1_3.md`: this guide
- `tests/test_guidelines_authors_contact.py`: UI and link regression coverage

## Test and run (Windows PowerShell)

```powershell
py -3.12 -m pytest -q
py -3.12 -X faulthandler -m dropen3
```

To review, open **Informations & Guidelines** → **Authors & Contact**.
Internet access is required only when opening a Scholar profile in your browser.
