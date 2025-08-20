from flask import Blueprint, render_template, request, jsonify, send_from_directory, current_app
from datetime import datetime
import os, threading, time
import pypyodbc
import traceback
from flask import send_file
from .config import Config


from app.services.hfsql import (
    format_date_hfsql, get_main_records,
    get_sub_records, load_communes
)
from app.services.generate_docs import generate_docx_and_zip

DSN = "DSN_ARTAUX"

main_bp = Blueprint('main', __name__)

@main_bp.route("/")
def index():
    return render_template("generate.html")

@main_bp.route("/generate", methods=["POST"])
def generate():
    try:
        data = request.get_json()
        start_date = datetime.strptime(data['start_date'], "%Y-%m-%d")
        end_date = datetime.strptime(data['end_date'], "%Y-%m-%d")

        hf_start = format_date_hfsql(data['start_date'])
        hf_end = format_date_hfsql(data['end_date'])

        conn = pypyodbc.connect(f"DSN={DSN}")
        cursor = conn.cursor()

        communes = load_communes(cursor)
        main_records = get_main_records(hf_start, hf_end, cursor)

        sub_records = {
            rec["no_interne"]: get_sub_records(rec["no_interne"], hf_start, hf_end, cursor, communes)
            for rec in main_records
        }

        zip_path = generate_docx_and_zip(main_records, sub_records, start_date, end_date)

        # Nettoyage auto après 60 secondes
        def cleanup(paths):
            time.sleep(60)
            for p in paths:
                try:
                    os.remove(p)
                except:
                    pass

        all_files = [os.path.join(current_app.config['OUTPUT_DIR'], f"{r['no_interne']}.docx") for r in main_records]
        all_files.append(zip_path)
        threading.Thread(target=cleanup, args=(all_files,)).start()

        return jsonify({"status": "OK", "download_link": "/download_zip"})

    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e),
            "trace": traceback.format_exc()
        }), 500
"""
@main_bp.route("/download_zip")
def download_zip():
    #return send_from_directory(current_app.config['OUTPUT_DIR'], "documents_fusionnes.zip", as_attachment=True)
    return send_from_directory("static/generated_docs", "documents_fusionnes.zip", as_attachment=True)
"""

@main_bp.route('/download_zip')
def download_zip():
    zip_folder = os.path.join("static", "generated_docs")  # pas "app/static", car "static" est à la racine pour Flask
    zip_filename = "documents_fusionnes.zip"

    full_path = os.path.join("app", zip_folder, zip_filename)
    if not os.path.exists(full_path):
        print(f"[ERREUR] Fichier ZIP non trouvé : {full_path}")
        return "Fichier ZIP non trouvé", 404

    return send_from_directory(zip_folder, zip_filename, as_attachment=True)

"""

@main_bp.route("/download_zip")
def download_zip():
    return send_from_directory(
        current_app.config['OUTPUT_DIR'],
        "documents_fusionnes.zip",
        as_attachment=True
    )
"""