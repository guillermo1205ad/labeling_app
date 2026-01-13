import os
import csv
import psycopg2

conn = psycopg2.connect(
    host="localhost",
    port=6544,
    dbname="labeling_db",
    user="labeling_user",
    password="labeling_pass123"
)
cur = conn.cursor()

csv_path = "/home/gperalta/labeling_app/muestra_ac2.csv"

def detect_delimiter(p):
    with open(p, "r", encoding="utf-8-sig", newline="") as f:
        header = f.readline()
    return ";" if header.count(";") > header.count(",") else ","

delim = detect_delimiter(csv_path)
print("Delimitador detectado:", repr(delim))

rows_read = 0
rows_updated = 0
rows_ambiguous = 0
rows_missing = 0

with open(csv_path, newline="", encoding="utf-8-sig") as csvfile:
    reader = csv.DictReader(csvfile, delimiter=delim)
    if reader.fieldnames:
        reader.fieldnames = [fn.strip().strip('"') for fn in reader.fieldnames]
    print("Columnas detectadas:", reader.fieldnames)

    for row in reader:
        rows_read += 1

        raw_path = (row.get("image_path") or row.get("path") or "").strip().replace("\\", "/")
        caption = (row.get("caption") or "").strip()

        if not raw_path:
            continue

        filename = os.path.basename(raw_path)

        # 1) Cuántas filas calzan con ese filename (para evitar sobreescrituras masivas por duplicados)
        cur.execute("SELECT COUNT(*) FROM images WHERE image_path LIKE %s", (f"%{filename}",))
        n = cur.fetchone()[0]

        if n == 0:
            rows_missing += 1
            continue
        if n > 1:
            rows_ambiguous += 1
            # imprime solo algunos para debug, pero NO actualiza para evitar daño
            print(f"⚠️ Ambiguo ({n} matches) para filename: {filename} -> NO se actualiza")
            continue

        # 2) Match único: actualizar
        cur.execute(
            "UPDATE images SET initial_ocr_text = %s WHERE image_path LIKE %s",
            (caption, f"%{filename}")
        )
        rows_updated += cur.rowcount

conn.commit()
cur.close()
conn.close()

print("\n=== RESUMEN ===")
print(f"📄 Filas leídas del CSV: {rows_read}")
print(f"✅ Filas actualizadas (match único): {rows_updated}")
print(f"❌ Filas sin match en BD: {rows_missing}")
print(f"⚠️ Filas ambiguas (duplicados en BD): {rows_ambiguous}")
print(f"CSV: {csv_path}")