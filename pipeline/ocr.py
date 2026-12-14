import numpy as np
import pymupdf
import cv2
from PIL import Image
from ocrmac import ocrmac
DPI = 300

def render(pdf_path, page_index):
    page = pymupdf.open(pdf_path)[page_index]
    page_pixels = page.get_pixmap(dpi=DPI, colorspace=pymupdf.csGRAY)
    page_array = np.frombuffer(page_pixels.samples, dtype=np.uint8).reshape(page_pixels.height, page_pixels.width).copy()
    return page_array

def preprocess(img_array):
    local_background = cv2.medianBlur(img_array, 41)
    dark = local_background < 110
    if dark.any():
        img_array = img_array.copy()
        img_array[dark] = 255 - img_array[dark]
    local_background = cv2.medianBlur(img_array, 41)
    norm = cv2.divide(img_array, local_background, scale=255)
    lo, hi = np.percentile(norm, [1,99])
    if hi-lo < 1:
        return norm
    out = (norm.astype(float) - lo) * 255.0 / (hi - lo)
    return np.clip(out, 0, 255).astype(np.uint8)

def apple_vision(image):
    h, w = image.shape
    results = ocrmac.OCR(Image.fromarray(image), recognition_level="accurate", language_preference=["en-US"]).recognize()
    final_text_list = []
    for line_text, conf, (x, y, bw, bh) in results:
        x0 = x * w
        y0 = (1 - y - bh) * h
        x1 = (x + bw) * w
        y1 = (1 - y) * h
        final_text_list.append({"text": line_text, "conf": float(conf), "bbox": [x0, y0, x1, y1]})
    return final_text_list

def to_text(lines):
    sorted_lines = sorted(lines, key=lambda r: ((r["bbox"][1] + r["bbox"][3]) / 2, r["bbox"][0]))
    rows = []
    for line in sorted_lines:
        y0, y1 = line["bbox"][1], line["bbox"][3]
        cy = (y0 + y1) / 2
        h = max(y1 - y0, 1)
        if rows and abs(rows[-1]["cy"] - cy) < 0.5 * h:
            rows[-1]["items"].append(line)
        else:
            rows.append({"cy": cy, "items": [line]})
    final_text = []
    for row in rows:
        items = sorted(row["items"], key=lambda it: it["bbox"][0])  # left to right
        final_text.append(" ".join(it["text"] for it in items))  # one line of text
    return "\n".join(final_text)
