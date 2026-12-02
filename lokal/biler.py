"""Find biler i et skråfoto og mal dem ud, før cellen tegnes.

Fotoets parkerede og kørende biler er ikke en del af kortet (bilerne på siden er simulerede), men ControlNet og
img2img holder fast i dem, så de bliver til hvide klatter. YOLO (COCO) finder biler, varebiler, busser og
motorcykler; deres felter males ud med omgivelserne (OpenCV-inpainting), før kanter og udgangsbillede laves.
"""
import os
import cv2, numpy as np

_model = None
KLASSER = [2, 3, 5, 7]          # COCO: bil, motorcykel, bus, lastbil


def find(bgr, sikkerhed=float(os.environ.get('BIL_SIKKERHED', 0.15))):
    """Maske (uint8, 255 = køretøj) over de køretøjer, YOLO finder i billedet."""
    global _model
    if _model is None:
        from ultralytics import YOLO
        _model = YOLO(os.environ.get('BIL_MODEL', '/modeller/yolo11x.pt'))
    maske = np.zeros(bgr.shape[:2], np.uint8)
    res = _model.predict(bgr, imgsz=int(os.environ.get('BIL_STR', 1536)), conf=sikkerhed, classes=KLASSER, verbose=False)[0]
    for x1, y1, x2, y2 in res.boxes.xyxy.cpu().numpy().astype(int):
        # Store felter er ikke biler set ovenfra i 0,1 m pr. pixel (en bus er ca. 120 x 30 px), men fx et tag.
        if (x2 - x1) * (y2 - y1) > 160 * 160: continue
        cv2.rectangle(maske, (x1 - 3, y1 - 3), (x2 + 3, y2 + 3), 255, -1)
    return maske


def fjern(bgr):
    """(billede uden køretøjer, maske)."""
    maske = find(bgr)
    if not maske.any(): return bgr, maske
    return cv2.inpaint(bgr, maske, 9, cv2.INPAINT_TELEA), maske


if __name__ == '__main__':        # prøve: python biler.py ind.jpg ud.jpg  (foto | maske lagt på | udmalet)
    import sys
    b = cv2.imread(sys.argv[1]); ren, m = fjern(b)
    vis = b.copy(); vis[m > 0] = (0.5 * vis[m > 0] + [0, 0, 127]).astype(np.uint8)
    cv2.imwrite(sys.argv[2], np.hstack([b, vis, ren]))
    print(sys.argv[1], 'køretøjsfelter:', cv2.connectedComponents(m)[0] - 1)
