# UK Policy Tracker

A deployable Flask web service that searches official UK Parliament records for a policy topic. It shows matching bills and latest stages, written questions and answers, written ministerial statements, Hansard search results, named parliamentarians, public parliamentary email/contact details, and clearly labelled LinkedIn search links.

## Deploy on Render

1. Put this folder in a GitHub repository (uploading the ZIP contents is fine).
2. In Render choose **New → Blueprint**, connect the repository, and approve `render.yaml`.
3. Once deployed, open the Render URL. To embed it on an existing site, link to it or use an iframe: `<iframe src="https://YOUR-SERVICE.onrender.com" width="100%" height="900"></iframe>`.

Render deploys repositories rather than accepting a block pasted into the Web Service form. If creating a Web Service manually, use build command `pip install -r requirements.txt` and start command `gunicorn app:app --workers 2 --threads 4 --timeout 90`.

## Run locally

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://localhost:10000. JSON is available at `/api/search?topic=housing` and health status at `/health`.

## Data and accuracy

- Bills, Members, contacts, written questions and statements come from official UK Parliament public APIs and require no key.
- Hansard currently lacks a documented stable JSON keyword-search endpoint, so the app conservatively parses its public search page. If Parliament changes its HTML, that section may temporarily return no results without breaking the other sources.
- The official Members API does not provide verified LinkedIn URLs. The app deliberately supplies a LinkedIn people-search link instead of guessing an account.
- Keyword matches are not an exhaustive legal or policy assessment. Every record links to its official source for verification.
- Public contact data should be used responsibly. Add rate limiting and a privacy notice before high-traffic public launch.

## Configuration

`MAX_RESULTS_PER_SOURCE` (default 8) controls results per source; `HTTP_TIMEOUT` (default 55 seconds) controls upstream timeouts. Parliament's public APIs can be slow, especially on Render's free tier.
