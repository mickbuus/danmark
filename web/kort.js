// Viser en bys tegnede kort som et zoombart billede.
const viser = window.viser = OpenSeadragon({
  id: 'kort',
  showNavigationControl: false,
  visibilityRatio: 1,
  constrainDuringPan: true,
  minZoomImageRatio: 1,
  maxZoomPixelRatio: 1.25,
  defaultZoomLevel: 0,
  homeFillsViewer: true,
  animationTime: 0.6,
  gestureSettingsMouse: { clickToZoom: false },
  // OpenSeadragons WebGL-tegner tegner via et ekstra lærred, der kopieres hvert billede, og hakkede på telefoner.
  // Canvas-tegneren er hurtigst her. Afprøvning: ?tegner=webgl.
  drawer: new URLSearchParams(location.search).get('tegner') || 'canvas',
});
document.getElementById('ind').addEventListener('click', () => { viser.viewport.zoomBy(1.6); viser.viewport.applyConstraints(); });
document.getElementById('ud').addEventListener('click', () => { viser.viewport.zoomBy(1 / 1.6); viser.viewport.applyConstraints(); });
// kort.json peger på den gældende udgave af zoomfliserne og må aldrig komme fra browserens lager.
fetch('kort.json', { cache: 'no-cache' }).then(r => r.json()).then(k => viser.open(k.fliser));
