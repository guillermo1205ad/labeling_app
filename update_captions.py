import psycopg2
import csv

# Configuración de conexión a Postgres
conn = psycopg2.connect(
    host="localhost",   # o 127.0.0.1
    port=6544,
    dbname="labeling_db",
    user="labeling_user",
    password="labeling_pass123"
)
cur = conn.cursor()

csv_path = "/home/gperalta/labeling_app/caption_jumbito.csv"

# Leer CSV e ir actualizando
with open(csv_path, newline="", encoding="utf-8") as csvfile:
    reader = csv.DictReader(csvfile)
    count = 0
    for row in reader:
        path = row["path"].strip()
        path = path.replace("/home/gperalta/labeling_app/src/", "")
        caption = row["caption"].strip()

        # Actualiza initial_ocr_text con el caption correspondiente
        cur.execute(
            "UPDATE images SET initial_ocr_text = %s WHERE image_path = %s",
            (caption, path)
        )
        count += 1

conn.commit()
cur.close()
conn.close()

print(f"✅ Se actualizaron {count} filas con captions desde {csv_path}")