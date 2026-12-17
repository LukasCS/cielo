// Prints dark hours from site/astro.js for the nights given as JSON on argv[2].
import { night } from "../site/astro.js";
const cases = JSON.parse(process.argv[2]);
console.log(JSON.stringify(cases.map(([lat, lon, d]) => night(lat, lon, d))));
