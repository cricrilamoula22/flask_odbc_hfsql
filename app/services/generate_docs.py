import os, zipfile
from docxtpl import DocxTemplate
from docx import Document
from docx.enum.text import WD_BREAK
import pprint

TEMPLATE_PATH = "app/templates/template.docx"
OUTPUT_DIR = "app/static/generated_docs"
os.makedirs(OUTPUT_DIR, exist_ok=True)

def generate_docx_and_zip(main_records, sub_records, start_date, end_date):
    generated_files = []

    for record in main_records:
        no_interne = record["no_interne"]
        doc = DocxTemplate(TEMPLATE_PATH)

        # Sub records directement sous forme de liste
        current_sub_records = sub_records.get(no_interne, [])
        print(f"Fusion du dossier {no_interne} avec {len(current_sub_records)} sous-enregistrements")

        context = {
            "main_record": record,
            "sub_records": current_sub_records,
            "start_date": start_date.strftime("%d/%m/%Y"),
            "end_date": end_date.strftime("%d/%m/%Y"),
            "page_break": '\f'
        }

        temp_path = os.path.join(OUTPUT_DIR, f"{no_interne}.docx")
        pprint.pprint(context)
        doc.render(context)
        doc.save(temp_path)

        # Ajout d’un saut de page après chaque document
        document = Document(temp_path)
        for para in document.paragraphs:
            if '\f' in para.text:
                para.text = para.text.replace('\f', '')
                run = para.add_run()
                run.add_break(WD_BREAK.PAGE)
        document.save(temp_path)

        generated_files.append(temp_path)

    # Création du ZIP
    zip_path = os.path.join(OUTPUT_DIR, "documents_fusionnes.zip")
    with zipfile.ZipFile(zip_path, "w") as zipf:
        for f in generated_files:
            zipf.write(f, os.path.basename(f))

    return zip_path
