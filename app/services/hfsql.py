from datetime import datetime

def parse_hfsql_date(val):
    try:
        if not val or str(val).strip() == '':
            return None
        # Adapter le format si nécessaire, ex: "YYYYMMDD"
        return datetime.strptime(val, "%Y%m%d")
    except Exception as e:
        print(f"Warning: date invalide HFSQL '{val}': {e}")
        return None


def format_date_hfsql(date_str):
    return datetime.strptime(date_str, "%Y-%m-%d").strftime("%Y%m%d")

def parse_surface(val):
    try:
        if val is None:
            return 0
        s = str(val).replace(' ', '').replace(',', '.').strip()
        return round(float(s) * 10000)
    except Exception as e:
        print(f"[parse_surface] Erreur avec '{val}': {e}")
        return 0

def format_superficie(m2):
    try:
        ha = m2 / 10000
        return f"{ha:.4f}".replace('.', ',') + " ha"
    except Exception as e:
        print(f"[format_superficie] Erreur avec '{m2}': {e}")
        return "?"


def get_main_records(date_debut, date_fin, cursor):
    query = f"""
SELECT 
    no_interne,
    CAST(date_complet AS VARCHAR(10)) AS date_complet,  -- forcer en texte
    no_pacage_demandeur,
    no_pacage_cedant
FROM t_demande
WHERE date_complet BETWEEN '{date_debut}' AND '{date_fin}'
  AND date_complet <> ''  -- éviter les valeurs vides
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    records = []

    for no_interne, date_complet, pac_dem, pac_ced in rows:
        cursor.execute(f"SELECT u_nom_raison_sociale FROM t_usager WHERE u_pacage = '{pac_dem}'")
        demandeur = (cursor.fetchone() or ["?"])[0]

        cursor.execute(f"SELECT adr_postale_1, adr_postalcp FROM t_usadresse WHERE adr_pacage = '{pac_dem}'")
        addr = cursor.fetchone()
        adrdem = f"{addr[0]}\n{addr[1]}" if addr else "?"

        cursor.execute(f"SELECT u_nom_raison_sociale FROM t_usager WHERE u_pacage = '{pac_ced}'")
        cedant = (cursor.fetchone() or ["?"])[0]

        records.append({
            "no_interne": no_interne,
            "date_complet": date_complet,
            "demandeur": demandeur,
            "adrdem": adrdem,
            "cedant": cedant
        })

    return records

def load_communes(cursor):
    """
    Charge la table t_commune dans un dictionnaire {code_insee_commune: libelle}
    """
    try:
        cursor.execute("SELECT code_insee_commune, libelle_commune FROM t_commune")
        communes = {str(row[0]).strip(): row[1] for row in cursor.fetchall()}

        # Debug temporaire
        print(f"Communes chargées : {len(communes)}")
        return communes
    except Exception as e:
        print(f"Erreur chargement communes : {e}")
        return {}


def get_sub_records(no_interne, date_debut, date_fin, cursor, communes):
    sub = []

    # --- Ateliers (inchangé) ---
    cursor.execute(f"""
        SELECT d.code_insee, a.lib_atelier, d.nb_atelier, u.libunite
        FROM t_demande_batiment d
        JOIN t_type_atelier a ON d.id_atelier = a.idt_type_atelier
        JOIN t_unite u ON d.unite = u.idt_unite
        WHERE d.id_interne = '{no_interne}'
    """)
    for code_insee, atelier, nb, unite in cursor.fetchall():
        code = str(code_insee).strip()
        libelle = communes.get(code, "?")

        sub.append({
            "type": "ateliers",
            "libelles": libelle,
            "code_insee": code,
            "ateliers": atelier,
            "nb_atelier": nb,
            "libunite": unite
        })

    # --- Parcelles : regroupées par commune ---
    cursor.execute(f"""
        SELECT pd.par_idsuf, pd.par_surface
        FROM t_parceldem pd
        WHERE pd.par_nointerne = '{no_interne}'
    """)

    parcelles_by_commune = {}  # dict commune => {'parcelles': [...], 'surface_tot': int}

    for par_idsuf, par_surface in cursor.fetchall():
        if not par_idsuf:
            continue

        insee_code = str(par_idsuf[0:5]).strip()
        libelle = communes.get(insee_code, "?")

        # Parsing du libellé parcelle (comme avant)
        w = par_idsuf[6:9]
        z = ''.join(filter(str.isalpha, par_idsuf[-10:]))
        x = ''.join(filter(str.isdigit, par_idsuf[-6:]))
        y = ''.join(filter(str.isalpha, par_idsuf[-6:]))

        parcelle_str = f"{w} {z}{x}{y}".strip()

        if libelle not in parcelles_by_commune:
            parcelles_by_commune[libelle] = {"parcelles": [], "surface_tot": 0}
        parcelles_by_commune[libelle]["parcelles"].append(parcelle_str)
        #parcelles_by_commune[libelle]["surface_tot"] += parse_surface(par_surface)
        surface_val = parse_surface(par_surface)
        print(f"[DEBUG] Parcelle: {par_idsuf}, par_surface brut: '{par_surface}', parsé: {surface_val}")
        parcelles_by_commune[libelle]["surface_tot"] += surface_val
        


    # Création d'un sous-record par commune
    for libelle, data in parcelles_by_commune.items():
        sub.append({
            "type": "parcelles",
            "libelles": libelle,
            "parcelles": " - ".join(data["parcelles"]),
            "superficie": format_superficie(data["surface_tot"])
        })

    return sub
