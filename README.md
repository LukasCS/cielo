# Cielo

A stargazing forecast for five places in northern Chile (Iquique, Calama, San Pedro de
Atacama, the Cerro Paranal area and Antofagasta). Every morning a scheduled job calls a
Cloud Run service. The service reads the last three nights of weather from Firestore,
forecasts the cloud cover for the next seven nights with a small scikit-learn model,
works out how long each night is fully dark and how much the Moon lights it, gives each
night a score from 0 to 100, stores the 35 forecasts in Firestore and publishes a
Pub/Sub message. A push subscription sends that message back to the service, which
stores an alert for every night that scores 50 or more.

Page (GitHub Pages, no server): https://lukascs.github.io/cielo/

**Stand-in for Google Cloud:** nothing here ran on Google Cloud and no Google account was
used. Firestore and Pub/Sub are the official emulators from the public Google Cloud CLI
image (`google/cloud-sdk:emulators`, no `gcloud auth`), the service is the same container
Cloud Run would run, and Cloud Scheduler is replaced by `tools/scheduler.py`, which calls
the same endpoint with the same headers on a timer. `deploy/deploy.sh` holds the gcloud
commands for a real project; it is written, not run.

**Simulated weather:** the machine this was built on could not reach Open-Meteo, so the
weather in `data/weather_sim.csv` comes from a seeded simulator (`cielo/weather.py`) with
the two patterns that matter in the north: coastal low cloud in winter and summer storms
inland. The model's error numbers below are on that simulated data: they show the method
and the pipeline work, not how good a real forecast would be. `tools/fetch_weather.py`
downloads the real history from Open-Meteo (free, no key) in the same layout; that step
is not run yet.

**Vertex AI not used:** it is a paid service. The model is a `HistGradientBoostingRegressor`
trained in the project and shipped inside the container.

## How it works

```
tools/scheduler.py (stand-in for Cloud Scheduler, real job: "0 8 * * *" America/Santiago)
  POST /tasks/refresh  with X-CloudScheduler: true
        |
Cloud Run container (Dockerfile, gunicorn on $PORT, non-root)
  reads observations/        <- Firestore   (last 3 nights per site)
  cloud model, 1 to 7 nights ahead          (cielo/model.py)
  dark hours, moonlight      (cielo/astro.py: Astronomical Almanac low-precision formulas)
  writes forecasts/<site>_<night>  -> Firestore   (35 documents, updated in place)
  publishes forecast-ready         -> Pub/Sub
        |
  push subscription -> POST /pubsub/push -> alerts/ for nights scoring 50 or more
GET /forecast?site=san-pedro, GET /alerts, GET /healthz
```

Score of a night: `100 x (1 - cloud)^1.5 x (0.4 + 0.6 x sky)`, where `sky` is the share of the
fully dark hours (Sun 18 degrees or more below the horizon) without moonlight, with moonlit
hours counted by how much of the Moon is dark. A clear night with no Moon scores 100; a clear
night under a full Moon scores 40. Labels: excellent 75+, good 50+, fair 25+, poor. This is
this project's own rule, not a standard index.

On Cloud Run, only the scheduler's service account may call `/tasks/refresh` (OIDC token,
checked by Cloud Run before the code runs). The local copy has no IAM, so the service checks
the `X-CloudScheduler` header instead when `REQUIRE_SCHEDULER_HEADER=1`.

## Run it

Needs Docker with Compose and Python 3.12 or newer.

```
pip install -r requirements.txt
python tools/see_it_run.py           # exit code 0 means every check passed
python tools/see_it_run.py --down    # the same, then stop and remove the containers
```

It builds the service image, starts the Firestore emulator, the Pub/Sub emulator and the
service, creates the topic and the push subscription, writes the last three nights of weather
to Firestore, checks that a call without the scheduler header is refused, starts the local
scheduler (every 30 s in the check) and waits for it to run the refresh by itself. Then it
checks the 35 forecasts, the Pub/Sub push and the alerts, the `/forecast` endpoint, and that
the second scheduled run updates the same documents. `--record` also writes `site/run.json`,
the recording the Pages page plays back.

Behind a TLS-inspecting proxy (as on the build machine) set `BUILD_CA_FILE=<ca file>`;
`PYTHON_IMAGE` and `GCLOUD_IMAGE` choose other copies of the two base images.

Tests without Docker: `pip install -r requirements-dev.txt` then `python -m pytest -q`.

Real weather (not run yet): `python tools/fetch_weather.py` then `python tools/train.py --data data/openmeteo.csv`.

## The page

`site/` is plain HTML, CSS and JavaScript. It shows the forecast from the recorded run,
replays the run's steps with their real timing, and has a calculator that runs in the tab:
pick a place and a date and it computes the dark hours, the moonless hours and the Moon's lit
fraction with `site/astro.js`, the same formulas as the service. A test runs the JavaScript
copy with Node and checks it gives the same numbers as the Python copy for five nights,
including the two nights a year the clocks change in Chile.

## Measured

`python tools/prove.py` re-measures each of these. On 2026-12-17, Linux container, 4 CPUs:

- 17 of 17 end-to-end checks on the emulators, 98.6 s for the whole check. The emulators and
  the service answered 5.0 s after start. The first scheduled refresh wrote 35 forecasts in
  963.1 ms, the second in 408.2 ms; 9 alerts, one for each night that scored 50 or more.
- 25 tests pass (`python -m pytest -q`).
- Astronomy against the ephem library, 2,000 times from 2024 to 2027 at San Pedro de Atacama:
  largest Sun altitude error 0.01 degree, Moon altitude 0.4 degree, Moon lit fraction 0.002.
  Dark hours agree with ephem's twilight times within 0.1 hour on five nights (test).
- Cloud model on the simulated data, trained on 2016 to 2024, tested on 24,710 forecasts made
  in 2025 and 2026 (1 to 7 nights ahead), mean absolute error in cloud percentage points:
  model 13.95, persistence 16.37, climatology 15.42. Training takes about 2 s.

Tested with Python 3.13.18 (tests and tools) and 3.12 (service container), Flask 3.1.3,
gunicorn 27.0.1, google-cloud-firestore 2.34.3, google-cloud-pubsub 2.44.1, scikit-learn
1.10.0, numpy 2.5.5, ephem 4.2.1, pytest 9.2.0, Node 22.23.5, Docker 29.10.1, Compose 5.8.1,
Google Cloud CLI 596.0.0 image (cloud-firestore-emulator 1.23.0, pubsub-emulator 0.8.38).
The model file is a pickle: train and run it with the same scikit-learn version.

## Not run yet

- Against real Google Cloud (Cloud Run, Cloud Scheduler, Firestore, Pub/Sub): not run. It
  needs an account with billing. `deploy/deploy.sh` is written, not run.
- Real weather from Open-Meteo: not run (not reachable from the build machine). The fetch
  script's parsing is tested on a hand-made response in Open-Meteo's format.
- Vertex AI: not used (paid).
- The GitHub Actions workflow: not run yet; there is no repository on GitHub yet. The
  action commit SHAs were looked up with `git ls-remote` on 2026-12-17.
- Windows: not run. The scripts find docker with `shutil.which` and read all output as UTF-8.

## Sources

- Sun and Moon: Astronomical Almanac, low-precision formulas for the Sun and the Moon
  (sections C and D); Jean Meeus, Astronomical Algorithms, 2nd ed., 1998. Checked against
  ephem 4.2.1.
- Emulators: Google Cloud CLI `gcloud emulators firestore` and `gcloud beta emulators pubsub`.
- Weather (for the real run): Open-Meteo Historical Weather API, CC BY 4.0.

## Screenshots

![Forecast from recorded run](shots/01-forecast-from-recorded-run.png)

![Replay of the run](shots/02-replay-of-the-run.png)

![New moon night computed in the tab](shots/03-new-moon-night-computed-in-the-tab.png)

![Model and architecture](shots/04-model-and-architecture.png)
