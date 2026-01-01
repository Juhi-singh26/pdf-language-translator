import fitz
import os
import io
from django.shortcuts import render
from django.http import HttpResponse
from deep_translator import GoogleTranslator
import pytesseract
from PIL import Image

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def translate_pdf_view(request):
    if request.method == "POST" and request.FILES.get("pdf_file"):
        uploaded_file = request.FILES["pdf_file"]
        font_path = os.path.join(os.path.dirname(__file__), "hindi_font.ttf")

        doc = fitz.open(stream=uploaded_file.read(), filetype="pdf")
        translator = GoogleTranslator(source="en", target="hi")

        for page in doc:

            
            page_dict = page.get_text("dict")
            redaction_spans = []

            for block in page_dict["blocks"]:
                if "lines" not in block:
                    continue

                for line in block["lines"]:
                    for span in line["spans"]:
                        text = span["text"].strip()

                        if not text or text.isnumeric() or len(text) < 2:
                            continue

                        try:
                            translator.translate(text)
                            redaction_spans.append(span)
                        except:
                            continue

            for span in redaction_spans:
                page.add_redact_annot(span["bbox"], fill=(1, 1, 1))

            if redaction_spans:
                page.apply_redactions()

            for span in redaction_spans:
                x0, y0, x1, y1 = span["bbox"]
                height = y1 - y0

                hindi_text = translator.translate(span["text"])

                page.insert_text(
                    (x0, y1 - height * 0.2),
                    hindi_text,
                    fontfile=font_path,
                    fontname="hindi",
                    fontsize=span["size"] * 0.75,
                    color=(0, 0, 0),
                )

           
            if page.get_text().strip():
                
                continue

            for img in page.get_images(full=True):
                xref = img[0]
                base = doc.extract_image(xref)
                pil_img = Image.open(io.BytesIO(base["image"]))
                img_rect = page.get_image_bbox(img)

                data = pytesseract.image_to_data(
                    pil_img,
                    output_type=pytesseract.Output.DICT,
                    config="--psm 6",
                )

                sx = img_rect.width / base["width"]
                sy = img_rect.height / base["height"]

                for i in range(len(data["text"])):
                    word = data["text"][i].strip()

                    if (
                        not word.isalpha()
                        or len(word) < 4
                        or word.isupper()
                    ):
                        continue

                    try:
                        hindi = translator.translate(word)

                        x = img_rect.x0 + data["left"][i] * sx
                        y = img_rect.y0 + data["top"][i] * sy
                        w = data["width"][i] * sx
                        h = data["height"][i] * sy

                        clean_rect = fitz.Rect(
                            x - 2,
                            y - 2,
                            x + w + 2,
                            y + h + 2,
                        )

                       
                        page.draw_rect(clean_rect, fill=(1, 1, 1))

                        
                        page.insert_textbox(
                            clean_rect,
                            hindi,
                            fontfile=font_path,
                            fontname="hindi",
                            fontsize=h * 0.65,
                            align=fitz.TEXT_ALIGN_CENTER,
                            color=(0, 0, 0),
                        )

                    except:
                        continue

        response = HttpResponse(doc.tobytes(), content_type="application/pdf")
        response["Content-Disposition"] = 'attachment; filename="final_translated.pdf"'
        return response

    return render(request, "translator/upload.html")
