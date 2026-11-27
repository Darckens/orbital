# Orbital

Project for the BAWE11 course (Bases du web), ENSIIE - 1A FISA, by Ibrahim BENKHERFELLAH.

Orbital is a small space mission control center. You can follow missions (status, launch date, budget, logbook) and manage the agencies that launch them.

Technologies: Python with FastAPI for the server, Jinja2 for the HTML pages, SQLite for the database, CSS and JavaScript without any framework on the client side.

## Running the site

These steps start from a Linux machine without Python. You need an Internet connection during the installation (for `apt` and `pip`) and `sudo` rights to install Python. Measured on Debian 13 (Python 3.13), starting from a machine without Python:

- Python: about 38 MB.
- The project and its libraries (the `.venv` folder): about 84 MB.
- The package lists downloaded by `apt update`: about 94 MB. They stay on the disk, but they are already there if `apt update` had been run before.
- During the installation, apt also uses about 100 MB of temporary files, deleted by `apt clean`.

So once installed, the site takes about 215 MB, and the installation never needs more than about 235 MB of free space.

### 1. Extract the archive

```bash
tar -xzf benkherfellah_ibrahim_fastapi.tar.gz
cd benkherfellah_ibrahim_fastapi
```

All the following commands are run in this folder.

### 2. Install Python

Python 3.10 or newer is required. The command `python3 --version` shows the version already installed, if there is one.

On Debian or Ubuntu:

```bash
sudo apt update
sudo apt install --no-install-recommends python3 python3-venv
sudo apt clean
```

`--no-install-recommends` installs only what is strictly needed, and `apt clean` deletes the downloaded packages and apt's temporary files once the installation is done.

On Fedora: `sudo dnf install python3` (the `venv` module is already included).

There is no database server to install: SQLite comes with Python.

### 3. Install the libraries

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --no-cache-dir -r requirements.txt
```

`--no-cache-dir` stops pip from keeping a copy of the downloaded files. The libraries are installed in the project's `.venv` folder, nothing is installed anywhere else.

### 4. Start the server

```bash
uvicorn app.main:app
```

Then open http://127.0.0.1:8000 in Firefox: the dashboard is displayed.

The next times, just go back to the folder and run `source .venv/bin/activate` then `uvicorn app.main:app`.

On the first start, the database `data/orbital.db` is created and filled automatically with demo data (5 agencies, 7 missions, 3 accounts). There is no SQL script to run.

- Stop the server: Ctrl+C.
- If port 8000 is already in use: `uvicorn app.main:app --port 8001`.
- Go back to the demo data: delete `data/orbital.db` and start again.
- Uninstall everything: delete the project folder (the `.venv` is inside it).
- Test on a phone (same Wi-Fi network as the computer): run `uvicorn app.main:app --host 0.0.0.0`, then open `http://COMPUTER_IP_ADDRESS:8000` in Firefox on the phone. The command `hostname -I` shows the computer's IP address (the first one in the list). I tested it this way on a real Android phone (Samsung Galaxy A20) with Firefox: every page works in mobile mode, including creating, editing and deleting missions and agencies.

## Using the site

Anyone can browse the site without signing in. To change data, you need an account:

| Username | Password | Role | What it can do |
|---|---|---|---|
| `visiteur` | `visiteur123` | Viewer | Browse only |
| `operateur` | `operateur123` | Operator | Create and edit missions and agencies, change a status, write in the logbook |
| `admin` | `admin123` | Administrator | Everything the operator does, plus delete a mission or an agency |

The pages:

- **Dashboard** (`/`): next launch, missions by status, recent telemetry, agencies.
- **Missions** (`/missions`): list with search, filters, sorting and pagination. Each mission has its own page with its logbook.
- **Agencies** (`/agences`): list of the agencies, with their number of missions and their budget.
- **Sign in** (`/login`).

At the bottom of every page:

- **FR / EN** changes the language of the site.
- **Desktop / Mobile** changes the layout. Without a choice, the site uses the mobile mode on a screen 860 pixels wide or less. In mobile mode, the menu opens with the three-bar button at the top right.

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
└── js/app.js            # Desktop/Mobile button, drawer menu, confirmations before deleting
templates/
├── index.html           # dashboard
├── img/astronaute.svg   # drawing of the 404 page
└── pages/               # shared skeleton, footer, sign in, missions, agencies, error pages
```
