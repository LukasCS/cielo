Cielo - stargazing forecast service for the Atacama on Cloud Run, Firestore and Pub/Sub | Google Cloud Run, Firestore, Pub/Sub, Cloud Scheduler, Python, scikit-learn, Docker

- Built a Cloud Run-ready service that a scheduled job calls to forecast 7 nights for 5 places in northern Chile, store 35 forecasts in Firestore and publish to Pub/Sub; a one-command check on the Firestore and Pub/Sub emulators passes 17 of 17 checks, the first refresh in 963.1 ms.
- Wired a Pub/Sub push subscription back into the service that stores an alert for every night scoring 50 or more (9 of 35 in the recorded run), and made repeated runs update the same 35 documents instead of adding new ones.
- Wrote the Sun and Moon positions from the Astronomical Almanac formulas in Python and JavaScript, within 0.01 degree (Sun) and 0.4 degree (Moon) of the ephem library over 2,000 test times, so the Pages page computes any night in the browser.

Skills: Google Cloud Run, Firestore, Pub/Sub (push subscriptions), Cloud Scheduler, Google Cloud emulators, Docker, Docker Compose, Python, Flask, scikit-learn, JavaScript, GitHub Actions
