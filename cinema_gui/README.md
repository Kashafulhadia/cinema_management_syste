# CINEORA

A desktop cinema booking app built with Python, CustomTkinter and SQLite.

## Run it

You need Python 3.10 or newer.

```
cd cinema_gui
python -m pip install -r requirements.txt
python main.py
```

The first start creates `cinema.db` with 19 movies, 3 halls, 5 days of shows and a few bookings.
A database from an older version gets the new movies the next time the app opens. Its accounts and bookings stay.

| Account  | Username | Password    |
|----------|----------|-------------|
| Admin    | `admin`  | `admin123`  |
| Customer | `ali`    | `cinema123` |

These are sample passwords. Change them in `cinema/seed.py` before the first start if other people will use the app.

## Folders

```
cinema_gui/
  main.py                    starts the app
  requirements.txt           libraries to install
  assets/
    posters/                 movie posters (originals, never changed by the app)
    theme/                   original logo, palette and photos
    logo.png  wordmark.png  lockup.png  icons/  seats/  backgrounds/     pictures the app uses
  tools/make_assets.py       draws those pictures again if you change the design
  cinema/
    config.py                settings: name, prices, refund rules, limits
    models.py                User, Movie, Hall, Show, Booking
    errors.py                errors that are shown to the user
    validation.py            checks for typed text
    payments.py              PaymentMethod and its card, wallet and cash classes
    database.py              all SQL
    services.py              all business rules
    seed.py                  sample accounts, halls, shows and bookings
    seat_view.py             what a customer sees from a seat (distance, position, angle)
    sample_movies.py         sample movies
    ui/
      theme.py               colours and fonts
      components.py          reusable buttons, banners, cards, tables, popups
      hall_3d.py             the 360 degree cinema hall (Panda3D)
      seat_map.py            the simple seat map
      seat_preview.py        the picture "Your view from this seat"
      artwork.py             loads pictures, draws the hall and the ticket
      app.py                 main window, sidebar and navigation
      motion.py              animation helpers and the switch to turn them off
      backdrop.py            the projector scene behind the first two screens
      welcome_screen.py      loading and welcome screen
      auth_screen.py         login and signup
      dashboard_screen.py    dashboard
      movie_screens.py       movie list, movie details, show times
      seat_screen.py         seat selection
      payment_screen.py      payment
      booking_screens.py     ticket, my bookings, cancel booking
      admin_screen.py        admin dashboard
  tests/                     automated tests
```

A screen calls a service, the service checks the rules, and the database stores the result:
`ui` -> `services.py` -> `database.py`

## Good to know

- **Refunds:** 100% a day or more before the show, 75% from 3 hours, 50% from 1 hour, then nothing.
- **Your view from this seat:** `seat_view.py` works out the distance, the position and the angle from the row and
  the column. `seat_preview.py` draws the picture with Pillow and explains how in its first lines. The distances
  are approximate.
- **360 degree hall:** hold a mouse button and drag to turn, use the wheel to zoom, click a seat. **View from**
  shows the screen from the chosen seat. The poster fills the whole screen and travels slowly, because a poster
  is tall and a cinema screen is wide. `hall_3d.py` starts with a short explanation. It needs Windows and
  Panda3D. Without them the simple map opens instead.
- **Animations** follow the Windows setting "Animation effects" (Settings, Accessibility, Visual effects).
- **Seats:** up to 6 per booking. VIP rows cost 50% more.
- **Coming soon:** give a movie a release date in Admin, Movies. It cannot have shows before that date.
- **Posters:** put a picture in `assets/posters`, then choose it in Admin, Movies, Edit. A missing or
  damaged picture shows a title card instead.
- **Start again:** close the app and delete `cinema.db`. This removes every account and booking.
- **Sample shows:** when every show in the database is over, the app adds 5 new days of sample shows.
- **Payment:** this is a practice payment. No money moves, and only the last 4 digits of a card are saved.
  To try the card form, use the test number `4111 1111 1111 1111`.

## Poster credits

These posters were added from Wikimedia Commons:

- Public domain: Night of the Living Dead, The Gold Rush, The Kid
- CC BY 3.0, (c) Blender Foundation: Sintel, Big Buck Bunny
- CC BY 4.0, (c) Blender Foundation / Blender Studio: Cosmos Laundromat, Sprite Fright

The other posters belong to their owners. Use them for class only, not in a published app.

## Tests

```
python -m unittest
```

The interface tests open the app window for a few seconds.
