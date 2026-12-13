# ai-from-zero-labs

The starter folder for the course "AI Engineer, from zero". It holds the locked setup, the sample configuration, the setup checks and one offline test. The lessons add the rest. The full walkthrough is the course lesson "Set up your Mac".

## Platforms

- macOS 14 or newer on Apple Silicon (M1 or newer), with zsh: the course platform. All the steps below are for it.
- Linux: only `uv sync --locked` and `uv run pytest tests -q` are tested (the CI file runs them on Ubuntu). The services, the Keychain steps and the local models are for macOS.

## Start

1. Install the tools: Homebrew, then `brew install git uv direnv` and `brew install --cask ollama-app orbstack visual-studio-code`.
2. Put this folder at `~/code/ai-from-zero-labs`, then run these lines in it:

   ```zsh
   cd ~/code/ai-from-zero-labs
   git init -b main                 # if the folder is not a git repo yet
   uv sync --locked                 # installs Python 3.13 and the exact libraries into .venv
   uv run pytest tests -q           # the first test: no network and no key
   cp .env.example .env
   cp .envrc.example .envrc && direnv allow
   git add -A && git commit -m "w00s: starter repo"
   ```

3. Start the services and pull the local models. Open the Ollama and OrbStack apps once first.

   ```zsh
   make up                          # Postgres with pgvector, and Phoenix
   make models                      # qwen3.5:4b and nomic-embed-text
   ```

4. Optional: put your API keys in the Keychain. The command asks for the key, so the key never goes in a file.

   ```zsh
   security add-generic-password -a "$USER" -s anthropic-api-key -U -w
   direnv reload
   ```

5. Check everything with `make doctor`. Fix each FAIL line from the top.

## Recovery

| Problem | Fix |
|---|---|
| `uv sync --locked` says the lock is out of date | You changed `pyproject.toml` by hand. Run `git checkout pyproject.toml uv.lock`, then use `uv add <library>`. |
| `.venv` is broken, or Python is the wrong version | `rm -rf .venv && uv sync --locked` |
| The first test fails on `data/bills.json` | `git checkout data/bills.json` |
| A lesson broke a file that worked | `git restore <file>`, or `git log` and `git checkout <commit> -- <file>` |
| `make doctor` shows FAIL for Ollama or Postgres | Open the Ollama and OrbStack apps, then run `make up` again |
| A key went into a commit | Revoke the key in the console of the provider first. Then make a new key. |

## Keys and data

- API keys live only in the macOS Keychain. `.env` and `.envrc` are git-ignored.
- `data/bills.json` holds made-up bills. Use only fake data in this repo.

## Licence

MIT, see `LICENSE`.
