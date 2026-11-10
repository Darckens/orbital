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

At first, the code was split into smaller files: one file per group of routes, one for the API schemas, one for the passwords, one for the demo data. The subject limits the server part to 10 files and the client part to 15, so I merged what belonged together to stay within these limits. That is why some files are quite long (`mission_pages.py`, `web.py`, `style.css`). Each file still has a single role, given in the tables below.

Server part (9 files):

| File | Role |
|---|---|
| `app/main.py` | Creation of the application, sessions, static files |
| `app/database.py` | Connection to SQLite, passwords, demo data |
| `app/models.py` | Database tables and lists of values (statuses, destinations...) |
| `app/web.py` | Tools shared by the pages: FR/EN translations, formatting, roles |
| `app/pages.py` | Dashboard, agencies, sign in, error pages |
| `app/mission_pages.py` | Mission pages |
| `app/api.py` | JSON API (automatic documentation at `/docs`) |
| `app/__init__.py` | Empty file, needed by Python |
| `requirements.txt` | Libraries to install |

Client part (13 files, in `templates/`):

| File | Role |
|---|---|
| `css/style.css` | Style sheet, desktop and mobile versions |
| `js/app.js` | Desktop/Mobile button, drawer menu, confirmations before deleting |
| `img/astronaute.svg` | Drawing of the 404 page |
| `index.html` | Dashboard |
| `pages/base.html` | Shared skeleton: title, menu, messages |
| `pages/pied.html` | Footer: credit, language, display mode |
| `pages/login.html` | Sign in |
| `pages/missions.html` | Mission list |
| `pages/mission.html` | Page of one mission |
| `pages/formulaire.html` | Creating and editing a mission |
| `pages/agences.html` | Agency list |
| `pages/agence.html` | Creating and editing an agency |
| `pages/erreur.html` | Error pages (404, access denied, server error) |