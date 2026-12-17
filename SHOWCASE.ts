  {
    slug: 'cielo',
    row: 2,
    skill: 'Google Cloud',
    name: 'Cielo',
    tagline: 'A stargazing forecast for the Atacama on Cloud Run, Firestore and Pub/Sub.',
    summary: [
      'Every morning a scheduled job calls a Cloud Run service that forecasts the cloud cover for the next seven nights at five places in northern Chile with a small scikit-learn model, works out the dark hours and the moonlight from astronomy formulas, and stores a 0 to 100 score per night in Firestore. A Pub/Sub push sends the result back to the service, which stores an alert for each night worth going out.',
      'It ran on the official Firestore and Pub/Sub emulators with no Google account; a local timer stands in for Cloud Scheduler. The weather inputs are simulated because the build machine could not reach Open-Meteo; a script fetches the real history for a retrain.',
    ],
    kinds: ['backend', 'data'],
    stack: ['Cloud Run', 'Firestore', 'Pub/Sub', 'Cloud Scheduler', 'Python', 'scikit-learn', 'Docker'],
    live: { url: 'https://lukascs.github.io/cielo/', label: 'Open the recorded forecast', embed: true },
    checks: ['17 of 17 checks on the emulators: 35 forecasts in Firestore, the Pub/Sub push stored 9 alerts, the second scheduled run updated the same documents.', '25 tests. Sun and Moon within 0.01 and 0.4 degree of the ephem library. Not run on real Google Cloud or on real weather data.'],
    shots: [
      { file: 'cielo-1', alt: 'The seven-night forecast grid for five places in northern Chile, coloured by score, from the recorded run.' },
      { file: 'cielo-3', alt: 'The in-tab calculator showing a new-moon night at San Pedro de Atacama with 7.67 hours of moonless darkness.' },
    ],
  },
