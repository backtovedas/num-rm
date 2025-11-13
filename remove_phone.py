import fitz, re, io
from PIL import Image
import pytesseract

phone = "9421851745"
infile = "DBMS-W22.pdf"
outfile = "DBMS-W22_redacted.pdf"

doc = fitz.open(infile)
for i, page in enumerate(doc):
    pix = page.get_pixmap(dpi=300)
    img = Image.open(io.BytesIO(pix.tobytes(output="png")))
    data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
    for j, txt in enumerate(data["text"]):
        s = re.sub(r"[^\d]", "", txt)
        if phone in s:
            x, y, w, h = data["left"][j], data["top"][j], data["width"][j], data["height"][j]
            img_w, img_h = img.size
            rect = fitz.Rect(
                x * page.rect.width / img_w,
                y * page.rect.height / img_h,
                (x + w) * page.rect.width / img_w,
                (y + h) * page.rect.height / img_h,
            )
            page.add_redact_annot(rect, fill=(1, 1, 1))
doc.save(outfile)
print("✅ Saved redacted file as:", outfile)
