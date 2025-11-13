

#!/usr/bin/env python
"""
Batch OCR-redact a phone number from all PDFs in a folder.

Usage:
    python3 batch_remove_phone.py --input-dir SEM5-ANSWERBOOK --output-dir SEM5-ANS --phone 9421851745 --recursive
"""

import argparse
import re
import io
from pathlib import Path
import fitz  # PyMuPDF
from PIL import Image

try:
    import pytesseract
    OCR_AVAILABLE = True
except Exception:
    pytesseract = None
    OCR_AVAILABLE = False

def process_pdf(infile: Path, outfile: Path, phone: str, dpi: int = 300):
    """
    Open infile, OCR each page and redact any OCR word box containing phone digits.
    Save outfile. Return list of pages redacted (1-based).
    """
    doc = fitz.open(str(infile))
    phone_digits = re.sub(r"[^\d]", "", phone)
    redacted_pages = []

    for i, page in enumerate(doc):
        # render to image for OCR
        pix = page.get_pixmap(dpi=dpi)
        img = Image.open(io.BytesIO(pix.tobytes(output="png")))

        if not OCR_AVAILABLE:
            # no OCR available; skip OCR step
            break

        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
        img_w, img_h = img.size
        page_w, page_h = page.rect.width, page.rect.height

        redacted_this_page = False

        n = len(data.get("text", []))
        for j in range(n):
            txt = data["text"][j]
            if not txt or txt.strip() == "":
                continue
            s = re.sub(r"[^\d]", "", txt)
            # direct match: the OCR chunk contains the phone digits
            if phone_digits and phone_digits in s:
                x, y, w, h = data["left"][j], data["top"][j], data["width"][j], data["height"][j]
                rect = fitz.Rect(
                    x * page_w / img_w,
                    y * page_h / img_h,
                    (x + w) * page_w / img_w,
                    (y + h) * page_h / img_h,
                )
                rect = rect + (-3, -2, 3, 2)  # small margin
                page.add_redact_annot(rect, fill=(1, 1, 1))
                redacted_this_page = True

            # heuristic: number may be split across two neighbour OCR tokens
            if not redacted_this_page and j + 1 < n:
                next_txt = data["text"][j+1] or ""
                combined = (txt + next_txt)
                combined_digits = re.sub(r"[^\d]", "", combined)
                if phone_digits and phone_digits in combined_digits:
                    # build bounding box covering both tokens
                    x1, y1 = data["left"][j], data["top"][j]
                    x2 = data["left"][j+1] + data["width"][j+1]
                    y2 = max(data["top"][j] + data["height"][j], data["top"][j+1] + data["height"][j+1])
                    rect = fitz.Rect(
                        x1 * page_w / img_w,
                        y1 * page_h / img_h,
                        x2 * page_w / img_w,
                        y2 * page_h / img_h,
                    )
                    rect = rect + (-3, -2, 3, 2)
                    page.add_redact_annot(rect, fill=(1, 1, 1))
                    redacted_this_page = True

        if redacted_this_page:
            redacted_pages.append(i+1)

    # save
    if redacted_pages:
        doc.save(str(outfile))
    else:
        # no redactions applied; save a copy (so output folder has a file)
        doc.save(str(outfile))
    doc.close()
    return redacted_pages

def main():
    p = argparse.ArgumentParser(description="Batch redact phone number from PDFs in a folder (OCR-based).")
    p.add_argument("--input-dir", "-i", required=True, help="Input directory containing PDFs")
    p.add_argument("--output-dir", "-o", required=True, help="Output directory for redacted PDFs")
    p.add_argument("--phone", "-p", default="9421851745", help="Phone number to remove (digits only or formatted)")
    p.add_argument("--dpi", type=int, default=300, help="Rendering DPI for OCR (higher = slower but more accurate)")
    p.add_argument("--recursive", "-r", action="store_true", help="Recursively process subfolders")
    args = p.parse_args()

    inp = Path(args.input_dir)
    out = Path(args.output_dir)
    if not inp.exists() or not inp.is_dir():
        print("Input directory does not exist or is not a directory:", inp)
        return
    out.mkdir(parents=True, exist_ok=True)

    pattern = "**/*.pdf" if args.recursive else "*.pdf"
    files = sorted(inp.glob(pattern))
    if not files:
        print("No PDF files found at:", inp)
        return

    print(f"Found {len(files)} PDF(s). OCR available: {OCR_AVAILABLE}")
    for f in files:
        # determine output path: preserve relative structure if recursive
        try:
            rel = f.relative_to(inp)
        except Exception:
            rel = f.name
        target_subdir = out / rel.parent
        target_subdir.mkdir(parents=True, exist_ok=True)
        out_name = f.stem + "_redacted.pdf"
        out_file = target_subdir / out_name

        print(f"Processing: {f} -> {out_file} ...", end=" ", flush=True)
        try:
            pages = process_pdf(f, out_file, args.phone, dpi=args.dpi)
            if pages:
                print(f"REDACTED pages {pages}")
            else:
                print("No matches found (saved copy).")
        except Exception as e:
            print("ERROR:", e)

if __name__ == "__main__":
    main()
