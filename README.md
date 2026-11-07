# Orbital

Projet du module BAWE11 (Bases du web), ENSIIE FISA, par Ibrahim BENKHERFELLAH.

Orbital est un petit centre de contrôle de missions spatiales. On peut y suivre des missions (statut, date de tir, budget, journal de bord) et gérer les agences qui les lancent.

Technologies : Python avec FastAPI pour le serveur, Jinja2 pour les pages HTML, SQLite pour la base de données, CSS et JavaScript sans framework côté client.

## Lancer le site

Ces étapes partent d'une machine Linux sans Python. Il faut une connexion Internet pendant l'installation (pour `apt` et `pip`) et les droits `sudo` pour installer Python. Mesuré sur Debian 13 : Python prend environ 26 Mo, le projet et ses bibliothèques environ 85 Mo. Si `apt update` n'avait jamais été lancé sur la machine, il ajoute environ 95 Mo de listes de paquets. Au total, il faut donc compter un peu plus de 200 Mo au maximum.

### 1. Extraire l'archive

```bash
tar -xzf benkherfellah_ibrahim_fastapi.tar.gz
cd benkherfellah_ibrahim_fastapi
```

Toutes les commandes suivantes se lancent dans ce dossier.

### 2. Installer Python

Il faut Python 3.10 ou plus récent. La commande `python3 --version` affiche la version déjà installée, s'il y en a une.

Sur Debian ou Ubuntu :

```bash
sudo apt update
sudo apt install --no-install-recommends python3 python3-venv
sudo apt clean
```

`--no-install-recommends` n'installe que le strict nécessaire, et `apt clean` supprime les paquets téléchargés une fois l'installation finie.

Sur Fedora : `sudo dnf install python3` (le module `venv` est déjà inclus).

Il n'y a pas de serveur de base de données à installer : SQLite est fourni avec Python.

### 3. Installer les bibliothèques

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --no-cache-dir -r requirements.txt
```

`--no-cache-dir` évite que pip garde une copie des fichiers téléchargés. Les bibliothèques sont installées dans le dossier `.venv` du projet, rien n'est installé ailleurs.

### 4. Démarrer le serveur

```bash
uvicorn app.main:app
```

Puis ouvrir http://127.0.0.1:8000 dans Firefox : le tableau de bord s'affiche.

Les fois suivantes, il suffit de revenir dans le dossier et de lancer `source .venv/bin/activate` puis `uvicorn app.main:app`.

Au premier démarrage, la base `data/orbital.db` est créée et remplie toute seule avec des données de démonstration (5 agences, 7 missions, 3 comptes). Il n'y a aucun script SQL à lancer.

- Arrêter le serveur : Ctrl+C.
- Si le port 8000 est déjà pris : `uvicorn app.main:app --port 8001`.
- Repartir des données de démonstration : supprimer `data/orbital.db` et relancer.
- Tout désinstaller : supprimer le dossier du projet (le `.venv` est dedans).
- Tester sur un téléphone (même réseau Wi-Fi que l'ordinateur) : lancer `uvicorn app.main:app --host 0.0.0.0`, puis ouvrir `http://ADRESSE_IP_DE_L_ORDINATEUR:8000` dans Firefox sur le téléphone. La commande `hostname -I` affiche l'adresse IP de l'ordinateur (la première de la liste).

## Utiliser le site

Tout le monde peut consulter le site sans se connecter. Pour modifier des données, il faut un compte :

| Identifiant | Mot de passe | Rôle | Ce qu'il peut faire |
|---|---|---|---|
| `visiteur` | `visiteur123` | Observateur | Consulter seulement |
| `operateur` | `operateur123` | Opérateur | Créer et modifier les missions et les agences, changer un statut, écrire dans le journal de bord |
| `admin` | `admin123` | Administrateur | Tout ce que fait l'opérateur, plus supprimer une mission ou une agence |

Les pages :

- **Tableau de bord** (`/`) : prochain tir, répartition des missions par statut, télémétrie récente, agences.
- **Missions** (`/missions`) : liste avec recherche, filtres, tri et pagination. Chaque mission a sa fiche avec son journal de bord.
- **Agences** (`/agences`) : liste des agences, avec leur nombre de missions et leur budget.
- **Connexion** (`/login`).

En bas de chaque page :

- **FR / EN** change la langue du site.
- **Bureau / Mobile** change l'affichage. Sans choix, le site prend le mode mobile sur un écran de 860 pixels de large ou moins. En mode mobile, le menu s'ouvre avec le bouton à trois barres en haut à droite.

## Organisation des fichiers

Au départ, le code était découpé en fichiers plus petits : un fichier par groupe de routes, un pour les schémas de l'API, un pour les mots de passe, un pour les données de démonstration. Le sujet limite la partie serveur à 10 fichiers et la partie client à 15, donc j'ai regroupé ce qui allait ensemble pour rester dans ces limites. C'est pour cela que certains fichiers sont assez longs (`mission_pages.py`, `web.py`, `style.css`). Chaque fichier garde un seul rôle, indiqué dans les tableaux ci-dessous.

Partie serveur (9 fichiers) :

| Fichier | Rôle |
|---|---|
| `app/main.py` | Création de l'application, sessions, fichiers statiques |
| `app/database.py` | Connexion à SQLite, mots de passe, données de démonstration |
| `app/models.py` | Tables de la base et listes de valeurs (statuts, destinations...) |
| `app/web.py` | Outils communs aux pages : traductions FR/EN, mise en forme, rôles |
| `app/pages.py` | Tableau de bord, agences, connexion, pages d'erreur |
| `app/mission_pages.py` | Pages des missions |
| `app/api.py` | API JSON (documentation automatique sur `/docs`) |
| `app/__init__.py` | Fichier vide, nécessaire à Python |
| `requirements.txt` | Bibliothèques à installer |

Partie client (13 fichiers, dans `templates/`) :

| Fichier | Rôle |
|---|---|
| `css/style.css` | Feuille de style, versions bureau et mobile |
| `js/app.js` | Bouton Bureau/Mobile, menu tiroir, confirmations avant suppression |
| `img/astronaute.svg` | Dessin de la page 404 |
| `index.html` | Tableau de bord |
| `pages/base.html` | Squelette commun : titre, menu, messages |
| `pages/pied.html` | Pied de page : crédit, langue, mode d'affichage |
| `pages/login.html` | Connexion |
| `pages/missions.html` | Liste des missions |
| `pages/mission.html` | Fiche d'une mission |
| `pages/formulaire.html` | Création et modification d'une mission |
| `pages/agences.html` | Liste des agences |
| `pages/agence.html` | Création et modification d'une agence |
| `pages/erreur.html` | Pages d'erreur (404, accès refusé, erreur serveur) |