import psycopg2
import csv

# Configuración de conexión
conn = psycopg2.connect(
    host="localhost",
    port=6544,
    dbname="labeling_db",
    user="labeling_user",
    password="labeling_pass123"
)
cur = conn.cursor()

# Contar total, con caption y sin caption
cur.execute("SELECT COUNT(*) FROM images;")
total = cur.fetchone()[0]

cur.execute("SELECT COUNT(*) FROM images WHERE initial_ocr_text IS NOT NULL AND initial_ocr_text <> '';")
con_caption = cur.fetchone()[0]

cur.execute("SELECT COUNT(*) FROM images WHERE initial_ocr_text IS NULL OR initial_ocr_text = '';")
sin_caption = cur.fetchone()[0]

print("📊 Resumen de captions en la tabla images")
print(f"   Total de imágenes: {total}")
print(f"   Con caption:       {con_caption}")
print(f"   Sin caption:       {sin_caption}")

# Exportar muestra de 10 imágenes con su caption
cur.execute("""
    SELECT image_path, initial_ocr_text
    FROM images
    WHERE initial_ocr_text IS NOT NULL AND initial_ocr_text <> ''
    LIMIT 10;
""")
rows = cur.fetchall()

csv_path = "/home/gperalta/labeling_app/captions_sample.csv"
with open(csv_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["image_path", "caption"])
    writer.writerows(rows)

print(f"✅ Muestra exportada a {csv_path}")

cur.close()
conn.close()