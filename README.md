# soundbar_controller

Control a Samsung soundbar (HW-Q990D) from the command line via the SmartThings API.

## Setup

```sh
python -m venv .venv                       # optional
pip install -r requirements.txt
cp .env.example .env                       # Windows: copy .env.example .env
                                           # then add your token to .env
git config core.hooksPath .githooks        # enable the secret-blocking hook
python soundbar.py devices
python soundbar.py status
```

See the docstring in `soundbar.py` for all commands.

## Safety

- `.env` is git-ignored; only `.env.example` (no values) is committed.
- The pre-commit hook blocks staged `.env` files, lines assigning tokens/secrets, and UUIDs
  (SmartThings tokens and device IDs are UUIDs). Git for Windows runs it with its bundled shell.
- If a token is ever committed or pushed, revoke it at https://account.smartthings.com/tokens
  and create a new one. Rewriting history alone isn't enough.
