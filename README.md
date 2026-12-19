# Carrerlyst 2.4 | AI Career Platform

Version 2.2: mobile outside-tap dismissal, automatic refresh after profile changes, broader live feed coverage, improved role matching and clearly labelled related matches. No fabricated vacancies. The free Render demo uses temporary SQLite; PostgreSQL is recommended for permanent accounts.
A profile-first AI career platform. React + Tailwind CSS, Django with session authentication, PostgreSQL for production (SQLite for local development). This React/Django codebase is independent of the earlier Sites preview. It includes improved job metadata, readable job details and original application links.

**Live demo:** https://carrerlyst.onrender.com/ (free Render SQLite, temporary data). The free PostgreSQL alternative is `render.postgres.free.yaml`. For permanent production data use PostgreSQL.

## Version 2.4 — backend hardening and integration transparency

- Database-backed refresh and request limits shared by web workers; per-provider query cache prevents repeated concurrent upstream requests. Login, registration and CV uploads have bounded attempts.
- Remotive public remote jobs feed, with original Remotive attribution/link, shared six-hour refresh and no sign-in wall for job listings. Public listings may be delayed by 24 hours; see https://remotive.com/remote-jobs/api and https://github.com/remotive-com/remote-jobs-api. Disable the integration if your usage does not comply with provider terms.
- Public and signed-in source readiness indicators show configured/disabled/setup required; no keys are exposed. Admin may set API credentials, model names and provider options. Existing provider keys must be provisioned by their owners; no substitute credentials or sample jobs are generated.
- Improved parsing of malformed listing HTML, SQL paging for anonymous/unfiltered jobs, explicit Boolean approval/consent, atomic registration, database health check, and safer error responses.
- Free Render filesystem remains temporary; no paid resources created. Daily production cron requires persistent PostgreSQL and an active scheduled service. Expiry without a publisher deadline is a freshness estimate, not proof the job remains open.

## Version 2.3 — job lifecycle and CV import

- Browse current listings as a guest, or toggle All active jobs without profile filtering. No match score is fabricated when no profile exists.
- Job cards open dedicated shareable detail routes with match score, source links, Apply Now and Tailor my resume. Guests must sign in before saving or tailoring.
- Import PDF/DOCX/TXT locally into editable profile fields. Scan/image extraction is optional, with explicit consent and an API-configured vision model. Review all imported fields. The document is not persisted.
- Active jobs have an indexed expiry and active flag. Records with a published deadline are retained and visible until that deadline unless marked closed. With no deadline, listings are visible only if last confirmed within 72 hours and not posted more than 30 days ago (when a posting date is supplied). Expired records remain stored for past resume history but are not offered in searches or detail routes.
- JSearch (OpenWeb Ninja, Google for Jobs) supports publisher-targeted queries for LinkedIn and Indeed. It does not use the official LinkedIn or Indeed APIs; publisher badges require a matching original listing URL. Direct employer links are preferred where provided. Coverage, quotas, freshness and redistribution rights depend on provider and publisher terms.

### Configure LinkedIn / Indeed coverage

1. Obtain a JSearch key at https://www.openwebninja.com/api/jsearch (confirm your plan permits storage and republication before enabling).
2. Django Admin → Integrations → Jsearch → enable and enter the private API key.
3. Options: `{"country":"pk","pages":2,"publisher_search":true,"default_location":"Pakistan"}`. Each search page consumes a credit, and each refresh can issue up to three queries. Pages are capped at five per query; adjust for budget.
4. Save, open the dashboard and refresh after completing the profile; then use the LinkedIn/Indeed source filter. Results are only shown if returned by the provider. Guest refresh checks approved free shared feeds: Arbeitnow, Jobicy and Remotive.
5. Optional recurring production task: `python manage.py recheck_jobs --limit 20` (each rechecked ID can consume a credit). A successful details response that omits an ID can indicate closure; failures do not mark jobs closed. Unknown closing dates remain uncertain. The paid Render cron example runs it daily.

Documentation: https://www.openwebninja.com/api/jsearch/docs and https://www.openwebninja.com/help/api/jsearch.

## Product flow

1. Sign up or log in. New accounts go to **Complete your profile**. Full name, target role and skills are required; users can enter employment preferences, education, experience, projects, languages, certifications and optional photo.
2. Save profile. The server searches configured live APIs, deduplicates and records source freshness. The dashboard shows relevant matches ranked by title, explicit skill mentions, experience and education evidence, and location/work-mode preferences.
3. Use the original job listing to apply. Save or open a vacancy, then click **Tailor CV**. Users can also build a general resume.
4. Choose Executive Teal, Editorial Rose or Classic ATS. Optionally enable model-assisted drafting. Directly edit the sections, name, accent color and portrait.
5. Prompt the assistant to revise the draft, or attach an image/PDF reference. AI interprets design and writing style, then generates a new version using the candidate's approved data; it does not copy third-party candidate details. Selectable A4 PDF is the complete export; the PNG preview contains page 1.
6. Approve factual claims before export. AI-generated wording is not guaranteed accurate; review it.

## Source structure

```
Carrerlyst_v2/
  frontend/
    src/
      App.jsx                 app shell and onboarding
      api.js                  same-origin session/CSRF API
      components/ui.jsx       shared UI and design system
      pages/
        Auth.jsx              registration and login
        Profile.jsx           onboarding and profile editor
        Jobs.jsx              ranked dashboard, filters and saved jobs
        Studio.jsx            resume canvas, AI prompts, reference upload
        Sources.jsx           integration and source status
      styles.css              Tailwind + responsive premium design
    package.json
    vite.config.js
  backend/
    manage.py
    config/                   Django configuration, URL routing, WSGI
    careers/
      models.py               profiles, jobs, resumes, caches, integrations
      migrations/
      admin.py                encrypted API keys, model registry
      views.py                authenticated JSON endpoints, exports
      services/
        providers.py           live API adapters
        aggregation.py         parallel bounded refresh, cache, persistence
        matching.py            explainable relevance scoring
        integrations.py        encrypted secrets and provider resolution
        resumes.py             AI prompt/reference processing, PDF generation
      management/commands/
        seed_integrations.py
        refresh_jobs.py
      tests.py                Django integration tests
  tests/test_core.py           pure Python service tests
  render.yaml                  web, PostgreSQL and daily cron
  build.sh
  requirements.txt
  .env.example
```

## Run locally

Use Python 3.12 and Node 22+. The web UI and backend run together in production.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
cp .env.example .env       # Windows: copy .env.example .env
cd backend
python manage.py migrate
python manage.py seed_integrations
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the URL Vite prints (usually http://localhost:5173/static/). Access Django Admin at http://127.0.0.1:8000/admin/. Use SQLite locally, or populate DATABASE_URL with your PostgreSQL URL. The frontend uses Vite proxy and Django session/CSRF; use the same browser hostname consistently.

To serve a production-like local build:

```bash
cd frontend && npm install && npm run build
cd ../backend && python manage.py collectstatic --noinput
python manage.py runserver
```

## Admin panel: API keys and models

Sign in to **/admin/** with the superuser you created. The Integrations list includes seeded entries; click an entry or Add integration.

| Provider | Key setup | Purpose |
| --- | --- | --- |
| OpenAI | https://platform.openai.com/api-keys | Resume drafting and image/PDF reference interpretation; choose a vision-capable model |
| Groq | https://console.groq.com/keys | Fast text drafting and edit fallback |
| Gemini | https://aistudio.google.com/apikey | Multimodal resume editing; use an available OpenAI-compatible Gemini model |
| Tavily | https://app.tavily.com/ | Discover current job-page links on recognized recruiting domains |
| Jobicy | No key for its public API | Remote roles; query by role and skill terms |
| Arbeitnow | No key for the public API | Multi-company job feed, largely Europe |
| Jooble | https://jooble.org/api/about | Keyword and location search; obtain access in intended market |
| Adzuna | https://developer.adzuna.com/ | Job keyword/location search; requires app ID + app key |
| Greenhouse | Configure authorized employer board slugs | Employer job board feeds |
| Lever | Configure authorized employer site slugs | Employer job postings feeds |

- Set the **Provider**, **Label**, **Model name** (for AI), **Enabled**, **Vision** (only if the model supports image input), and **Priority** (lower runs first).
- Paste the key into **API key**, which is masked and write-only. It is encrypted at rest using Fernet. Keep SECRET_KEY (or optional INTEGRATION_ENCRYPTION_SECRET) stable across web and cron, and back it up securely. Never put credentials in Options or commit them to Git.
- Add more than one model for each AI provider. The assistant tries configured models in priority order; image/PDF references require at least one model marked vision-capable. Models need Chat Completions compatibility and JSON output support. An unavailable model can be replaced without code changes.
- Adzuna: paste app key in API key; enter Options as {"app_id":"YOUR_APP_ID","market":"gb"}. Select a market supported by your account. Not every country is supported.
- Greenhouse and Lever: set Options as {"boards":"company-one,company-two"}. Use employer board/site identifiers for boards you are authorized to aggregate. Up to eight boards per integration; provider API limits apply.
- Enable Jobicy/Arbeitnow by default. For third-party API integrations, check terms, attribution, access and quota before enabling in a commercial app.
- Tavily is **web discovery**, not a structured job board or proof a job is active. Those results only appear with the Web discoveries filter, are clearly marked, and link to the source. No LinkedIn/Indeed scraping.
- Admin setting changes affect next requests. API keys are not exposed by the React API. Environment variable defaults are supported, but seeded disabled records must be enabled explicitly to use env keys.
- Daily AI requests per account default to 10; adjust AI_DAILY_LIMIT. Use provider-side spend limits in production; review signup abuse prevention and terms before a public launch.

References: https://jobicy.com/jobs-rss-feed ; https://www.arbeitnow.com/blog/job-board-api ; https://help.jooble.org/en/support/solutions/articles/60001448238-rest-api-documentation ; https://developer.adzuna.com/overview ; https://developer.adzuna.com/docs/terms_of_service ; https://developers.greenhouse.io/job-board.html ; https://github.com/lever/postings-api ; https://docs.tavily.com/documentation/api-reference/endpoint/search ; https://console.groq.com/docs/quickstart ; https://ai.google.dev/gemini-api/docs/openai .

## Render deployment

This repository provides a free testing Blueprint (`render.yaml`) and a separate paid production example (`render.production.yaml`).

1. In Render, select **New → Blueprint**, connect this repository, and review the resources before deploying.
2. The default free Blueprint provisions a Python web service and PostgreSQL. Free service limits, inactivity, database expiration and quotas apply. No paid cron is included; refresh manually after profile completion or using Refresh jobs.
3. For administration, set `RENDER_ADMIN_EMAIL` and `RENDER_ADMIN_PASSWORD` as private Render environment variables and redeploy. The bootstrap command creates an admin only if the email does not already exist. Remove the password environment variable after successful creation. Never commit credentials.
4. Access `/admin/` and enable/configure integrations. Keys from the earlier preview are not migrated. Public no-key feeds can operate when enabled; AI and paid API features require valid provider keys.
5. For daily scheduled refresh and longer-term production hosting, review the paid example Blueprint and its costs. Share the same stable SECRET_KEY and database with the cron service.

Official docs: https://render.com/docs/deploy-django · https://render.com/docs/blueprint-spec · https://render.com/docs/cronjobs

### Source bundle

The initial GitHub upload contains `carrerlyst-source.zip` with the full editable frontend, backend, migrations and tests. Unzip it to access the source tree locally. The root build script extracts this bundle and runs the normal application build automatically on Render.

## Matching and updates

The matching score is an explainable relevance estimate, not a hiring probability. Role overlap, confirmed skill mentions, education and experience keyword evidence, level and preferences influence ranking. Hard mode/location/type mismatches are excluded by default; broader filters are optional. Remote geographic restrictions can still require manual confirmation. Job results are capped per provider, cached per query for one hour and shown with sources/freshness. Provider rates and availability constrain coverage; a job may close before the next refresh. Cached/unavailable source status is visible, and no fictitious listings substitute for a failed source. New job badges require a recent date supplied by the job source. Profile save and manual refresh are implemented; daily cron is available in the paid production configuration. No promise that every available job is covered.

## API endpoints

| Method | Endpoint |
|---|---|
| GET | /api/session/ |
| POST | /api/register/, /api/login/, /api/logout/ |
| GET/PUT | /api/profile/ |
| GET | /api/sources/, /api/jobs/?q=&mode=&broader=0&discoveries=0&page=1 |
| POST | /api/jobs/refresh/, /api/jobs/{id}/save/ |
| GET/POST | /api/resumes/ |
| GET/PUT/DELETE | /api/resumes/{id}/ |
| POST multipart | /api/resumes/{id}/revise/ (prompt, optional reference and reference_consent) |
| GET | /api/resumes/{id}/pdf/, /api/resumes/{id}/image/ |

## Validation and known limits

```bash
PYTHONPATH=backend python -m unittest discover -s tests -v
cd backend && python manage.py check && python manage.py test careers
cd ../frontend && npm run build
```

In the current workspace: seven service tests passed (matching, deduplication, provider adapter, query privacy, PDF pagination, image/PDF references and mocked AI revision), and Python source compilation passed. Two Django integration tests are provided; they, React compilation, real API calls and a Render deployment must still be validated in an environment with package access and credentials. The workspace could not install Django or npm dependencies due to restricted package registry access. No real provider credentials were embedded. The optional photo and AI prompt/ref features generate original layout variations using three controlled template families; the renderer does not generate arbitrary raster image resumes or pixel-identical copies of reference designs. A PNG export is derived from the designed PDF (first page), maintaining consistent readable text in the PDF. English/Latin text is best supported by the built-in PDF fonts. Use Classic ATS for parsing compatibility. This is a source rebuild, not a migration of existing users' data or API keys from the old site. The old live site remains unchanged. For production, add email verification/password reset, monitoring, backups, anti-abuse controls and load testing as needed.
