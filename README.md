# Cinema Management System (CINEORA)

A console program for a cinema: movies, halls, shows, customers, ticket booking, refunds,
coupons, loyalty points, reports and saving to a file. Object Oriented Programming project.

## Run it

You need Python 3.8 or newer. No extra libraries are needed.

```
python main.py            interactive menu
python main.py --demo     automatic demo
python main.py --test     run the 71 tests
```

Start with **3. Load demo data**, then try **6. Requirements map** to see each OOP concept working.

- Admin password: `admin123`
- Demo customer: phone `0300-1234567` (Ali Raza)
- Saved data: `data/cinema_data.json`, made the first time you choose **4. Save data to file**

## Folders

```
main.py            program start
config.py          settings and constants
errors.py          our own error classes
helpers.py         validation, date, seat and table functions
OOP_MAP.md         where each OOP concept is used
models/            movie, hall, show, customer, coupon, booking
tickets/           Ticket and its children
payments/          PaymentMethod and its children
services/          cinema (main logic), reports, saving, demo data
ui/                menus and the Requirements map
tests/             automatic tests
data/              saved data
cinema_gui/        a separate graphical program, see cinema_gui/README.md
```

`ui` uses `services`, `services` use `models`, `tickets` and `payments`, and all of them use
`helpers.py`, `errors.py` and `config.py`.

## Web version (cinema_web)

The same cinema in a browser. All its logic comes from one file,
`cinema_gui/cinema/logic.py`, which the desktop app uses too. Only the pages are new.

Run it on your computer, then open http://127.0.0.1:8000:

    python -m pip install -r cinema_web/requirements.txt
    python -m cinema_web.app

Tests: `python -m unittest cinema_web.tests.test_web`

On Render:

- Build command: `pip install -r cinema_web/requirements.txt`
- Start command: `gunicorn "cinema_web.app:create_app()" --workers 1 --threads 8`
- Environment variables: `SECRET_KEY` and `ADMIN_PASSWORD` (both required)

On the free plan the saved data is erased when the service restarts, and the sample data is added again.

## One-file version with separate pages

- `cinema_management_system.py` has all the logic in one file, with the OOP concept written at each place.
- `database.py` saves and reads the data. All SQL is there.
- `pages/` has one file for each page of the website. `posters/` has the movie pictures.

Run it, then open http://127.0.0.1:8000:

    python -m pip install -r requirements.txt
    python cinema_management_system.py            the website
    python cinema_management_system.py --demo     every OOP concept in the terminal
    python cinema_management_system.py --test     the self tests

## The 3D hall on the website

`hall_scene.py` (Python) works out where every chair, step and wall stands. `static/hall3d.js` draws it in the
browser with Three.js (`three.module.min.js`, version 0.170, MIT licence). Without 3D the simple map is shown.
