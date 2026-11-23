# CAS inbox (local only)

Put your **CAMS / KFintech CAS PDF** here, for example:

```
cas_inbox/statement.pdf
```

Everything in this folder except this README and `.gitkeep` is ignored by git
via the local `.gitignore`, so the PDF and its password can never be committed.
Do not rename or remove that `.gitignore`.

Put the CAS password(s) in `.env` in this folder (it is ignored by git). Any key
containing `PASSWORD` works, in `=` or `:` form; CDSL and CAMS often differ:

```
CAS_PASSWORD=your-cdsl-password
CAS_PASSWORD_CAMS=your-cams-password
```

The runner loads `cas_inbox/.env` automatically and tries every configured
password on each PDF. Values are never printed or logged. The file is plain text
on disk — delete it after the run if that matters to you.

Then, once the branch merge is done, run:

```powershell
py -3.12 scripts/run_local_cas.py cas_inbox/statement.pdf --as-of 2026-10-31
```

from this repository root. The runner parses in memory, writes nothing, and
refuses to print output that matches PAN/email/phone/folio patterns.
