# TECH SIGNAL operations

## Daily publishing flow

1. GitHub Actions collects recent RSS entries at 4:15 and 5:15 AM America/Chicago (10:15 and 11:15 UTC during standard time). The `news-candidates` artifact is unverified research input, never publishable copy.
2. The editorial automation researches the prior 24 hours, checks primary sources and credible independent reporting, writes original copy, and updates `public/editions.json` through a reviewed Git commit.
3. `scripts/tech_signal.py validate --require-today` rejects malformed or missing daily editions. It checks the whole archive, ordering, required fields, source labels, HTTPS URLs, embedded credentials, private addresses, duplicates and size limits.
4. Render deploys the `main` branch from `public`. Browser CI first tests a local static server in six Playwright profiles, then waits for all public assets to match the same checkout before running the same suite against production.
5. Publishing checks run again after the editorial deadline. A failure means the live site keeps its last successful edition and displays an honest freshness warning.

## Manual checks

```sh
python3 scripts/tech_signal.py validate --require-today
python3 -m unittest discover -s tests -p 'test_*.py' -v
npm ci
npx playwright install --with-deps chromium firefox webkit
python3 -m http.server 4173 --bind 127.0.0.1 --directory public
BASE_URL=http://127.0.0.1:4173 npm run test:browser
```

To check deployment integrity without waiting:

```sh
python3 scripts/tech_signal.py verify-assets --attempts 1 --delay 0
```

That command compares exact SHA-256 hashes for `index.html`, `site.css`, `site.js`, `favicon.svg` and `editions.json`. A matching archive alone is not a successful deployment.

## Editorial rules

- Never publish RSS text as verified reporting. Feed titles and URLs are untrusted candidate data.
- Prefer primary documents plus at least one credible independent report when available.
- State clearly when a claim is an allegation, company statement, preliminary finding, retrospective item or partial edition.
- Do not invent citations, dates, product details, test results or quotes.
- Preserve chronological archive order. Correct factual errors in place and describe material corrections in the edition note.
- If verification cannot be completed, keep the last good edition live. Do not fill the date with unsourced copy.

## Failure recovery

### Browser setup fails

Check the earliest failed step. The workflow deliberately pins `ubuntu-24.04`, Playwright and action commit SHAs. A browser-install failure is an environment failure, not evidence that a website profile failed.

### Local browser tests fail

Open the `local-browser-test-report` artifact. Fix the site or test, rerun locally, then push. Do not deploy a known failing build.

### Live deployment does not match

Inspect the Render deploy for service `srv-dc3f8jgu01pc73egsqb0`. Confirm the deployed commit, build result and `public` publish path. Wait for any in-progress deploy before triggering another. If the latest commit never queued despite auto-deploy being enabled, trigger one deploy of the latest linked branch and monitor it to `live`. Then rerun the live browser job.

### Today's edition is missing

The site should continue showing the archive with a freshness warning. Investigate the editorial automation and its source access. Publishing checks must remain red until a source-backed edition is committed and deployed.

## Reliability evidence

Record each daily editorial commit, Render deploy ID, publishing-check run and browser-test run. Seven consecutive successful unattended editions is the target; it must not be claimed until seven real days of evidence exist.
