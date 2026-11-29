// Viser en bys tegnede kort som et zoombart billede.
const viser = window.viser = OpenSeadragon({
  id: 'kort',
  tileSources: 'kort.dzi',
  showNavigationControl: false,
  visibilityRatio: 1,
  constrainDuringPan: true,
  minZoomImageRatio: 1,
  maxZoomPixelRatio: 1.25,
  defaultZoomLevel: 0,
  homeFillsViewer: true,
  animationTime: 0.6,
  gestureSettingsMouse: { clickToZoom: false },
});
document.getElementById('ind').addEventListener('click', () => { viser.viewport.zoomBy(1.6); viser.viewport.applyConstraints(); });
document.getElementById('ud').addEventListener('click', () => { viser.viewport.zoomBy(1 / 1.6); viser.viewport.applyConstraints(); });
