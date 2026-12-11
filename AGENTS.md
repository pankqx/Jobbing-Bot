# AGENTS.md: Jobbing-Bot — daily internship/job assistant

Instructions for AI coding agents (Claude Code, Codex, Cursor, Copilot and others) working in this repository. People can read it too.

## What this is
Finds postings, works out the concepts each role needs, compares them with what Pankaj can prove (`profile/facts.json` + GitHub), tailors a one-page resume PDF and drafts cold emails.

## Stack
Python (`jobbot/`), LaTeX resume engine (`resume_engine/`), a GitHub Pages UI, a daily GitHub Actions run.

## Run it
```bash
python3 --version            # 3.9+, no pip packages needed
python -m jobbot ui            # local visual editor
python -m jobbot analyze --file jd.txt
python -m jobbot tailor --file jd.txt --title "AI Intern" --company X
python -m jobbot daily         # fetch + match + tailor + digest
```

## Deploy
GitHub Actions (daily) + GitHub Pages UI.

## Layout
- `.github/`: GitHub Actions (build / deploy)
- `docs/`: documentation and notes
- `jobbot/`: Python package
- `profile/`: facts used for resumes
- `resume_engine/`: LaTeX resume engine
- `tests/`: automated tests
- `tools/`: developer tools

## Project rules
- Never put a claim on a resume that is not in `profile/facts.json`.
- Block and flag any posting that asks for money.
- No phone number on generated resumes.

## Owner rules (same in every one of Pankaj's repos)

### Git identity: hard rule
- Author every commit as the owner only:
  ```bash
  git config user.name "pankqx"
  git config user.email "pankqx@gmail.com"
  ```
- Never commit with `17rhytms@gmail.com` or any other email.
- No `Co-Authored-By` lines, no "Generated with ..." lines, no AI or tool names and no session links in commit messages, PR titles or PR descriptions.
- Small commits with plain messages that say what changed. Never push a broken build to `main`.

### Safety
- Never commit secrets: `.env` files, API keys, tokens, service-role keys, passwords. Keep `.env.example` (if any) up to date with the names only.
- Do not commit `node_modules/`, build output, caches or editor junk.
- Do not add a dependency without saying what it does and why it is needed.

### Working with Pankaj
- Pankaj rebuilds and extends these projects himself with his private build guides. When he asks how something works or asks for help with a step, explain it in plain English and give a hint first. Write the full solution only when he asks for it.
- Prefer readable code over clever code. Add a short comment where the reason is not obvious.
- Update the README when setup or behaviour changes.
