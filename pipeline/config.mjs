// Fælles opsætning for flise-pipelinen.
// Alle fliser ligger i ét gitter i kameraets billedplan, så nabofliser støder præcist op til hinanden.
export default {
  name: 'aalborg-havnefront',
  // Gitterets midtpunkt (havnefronten ved Aalborg Slot / Utzon Center)
  center: { lat: 57.0495, lon: 9.9245, height: 42 }, // højde over ellipsoiden (havniveau er ca. 40 m her)
  headingDeg: 45,      // kiggeretning, grader med uret fra nord
  elevationDeg: 45,    // kameraets højde over horisonten
  tileSizePx: 1024,
  tileGroundWidthM: 220, // bredden af en flise målt på tværs af kiggeretningen
  cols: 5,
  rows: 4,
  errorTarget: 2,      // lavere = flere detaljer fra Google (og flere forespørgsler)
};
