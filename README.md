# Orbital

A small space mission control center: follow missions (status, launch date, budget, logbook) and manage the agencies that launch them, through web pages and a JSON API.

> Project for the BAWE11 course (Bases du web), ENSIIE, first year, by Ibrahim BENKHERFELLAH.

## Features

- **Dashboard**: next launch with countdown, missions by status, recent telemetry, agencies.
- **Missions**: search, filters, sorting and pagination (criteria kept in the session), mission page with its logbook.
- **Status workflow**: a mission goes from Draft to Planned, In flight, then Completed, and can be aborted at any step before the end. Any other transition is refused.
- **Agencies**: create, edit and delete; deletion is refused while missions are still linked to the agency.
- **Roles**: viewer, operator and administrator, with passwords hashed by bcrypt and signed session cookies.
- **JSON API** with automatic documentation at `/docs`, protected by the same roles as the pages.
- **French / English** interface and a **mobile layout** under 860 pixels wide.

## Tech stack

Python 3.10+ · FastAPI · SQLModel (SQLAlchemy + Pydantic) · SQLite · Jinja2 · CSS and JavaScript without framework · bcrypt

## Run it

```bash
git clone https://github.com/Darckens/orbital.git
cd orbital
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app
```

Then open http://127.0.0.1:8000. On the first start, `data/orbital.db` is created and filled with demo data (5 agencies, 7 missions, 3 accounts).

- Port 8000 already in use: `uvicorn app.main:app --port 8001`.
- Back to the demo data: delete `data/orbital.db` and start again.
- Test on a phone on the same network: `uvicorn app.main:app --host 0.0.0.0`, then open `http://<computer IP>:8000`.

### Configuration

| Variable | Role |
|---|---|
| `ORBITAL_SECRET_KEY` | Key that signs the session cookies. Without it, a random key is generated at each start, so sessions are lost on restart. Set it for any shared deployment. |
| `ORBITAL_PAGE_SIZE` | Missions per page in the list (default: 8). |

## Demo accounts

Anyone can browse the site without signing in. Changing data requires an account:

| Username | Password | Role | Can do |
|---|---|---|---|
| `visiteur` | `visiteur123` | Viewer | Browse only |
| `operateur` | `operateur123` | Operator | Create and edit missions and agencies, change a status, write in the logbook |
| `admin` | `admin123` | Administrator | Everything the operator does, plus delete missions and agencies |

## JSON API

Reading endpoints are public. Writing requires a signed-in session with the Operator or Administrator role; deleting a mission and listing accounts require the Administrator role. Anonymous calls get `401`, insufficient roles get `403`.

In a browser, sign in on `/login`, then use the interactive documentation at `/docs`. With curl:

```bash
curl -c cookies.txt -d "username=operateur&password=operateur123" http://127.0.0.1:8000/login
curl -b cookies.txt -H "Content-Type: application/json" \
     -d '{"code": "TEST-1", "name": "Test mission", "agency_id": 1, "destination": "MOON", "launch_date": "2030-01-01"}' \
     http://127.0.0.1:8000/api/missions
```

## File organization

```
app/
├── main.py              # creation of the application: sessions, error handlers, static files, routes
├── config.py            # settings: paths, environment variables, application identity
├── database.py          # connection to SQLite
├── security.py          # password hashing (bcrypt) and role checks
├── seed.py              # demo data inserted on the first start
├── models/
│   ├── enums.py         # statuses, destinations, log levels, roles and allowed status transitions
│   └── tables.py        # database tables: agencies, missions, logbook, accounts
├── schemas.py           # JSON API input and output schemas
├── services/
│   ├── agencies.py      # agency statistics, form reading and validation
│   ├── mission_search.py  # mission list: search criteria kept in session, sorting, pagination
│   └── missions.py      # mission form validation, status changes, logbook
├── routers/
│   ├── dashboard.py     # dashboard (/)
│   ├── missions.py      # mission pages (/missions)
│   ├── agencies.py      # agency pages (/agences)
│   ├── auth.py          # sign in, sign out, language
│   └── api/             # JSON API (/api, automatic documentation at /docs)
├── i18n.py              # FR/EN translations
├── locales/             # fr.json, en.json
├── templating.py        # Jinja2 templates, data shared by every page, flash messages
├── formatting.py        # display filters: dates, countdown, amounts
└── errors.py            # error pages (404, access denied, server error) and redirect to sign in
static/
├── css/                 # base, layout, components, dashboard, pages, responsive
└── js/app.js            # mobile layout switch, drawer menu, confirmations before deleting
templates/
├── index.html           # dashboard
├── img/astronaute.svg   # drawing of the 404 page
└── pages/               # shared skeleton, footer, sign in, missions, agencies, error pages
```
