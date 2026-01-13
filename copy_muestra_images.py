import os
import csv
import shutil
from collections import defaultdict

CSV_PATH = "/home/gperalta/labeling_app/muestra_ac2.csv"
SRC_ROOT = "/home/gperalta/dataset_finetuning_llava"
DST_ROOT = "/home/gperalta/labeling_app/src/data/words_cropped_raw"

# Si tu CSV usa ; (típico en tus archivos), lo detectamos simple:
def sniff_delimiter(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
    # preferimos ; si aparece bastante
    return ";" if sample.count(";") >= sample.count(",") else ","

def build_index(root):
    """
    Indexa todas las imágenes bajo SRC_ROOT por:
    - ruta relativa (desde SRC_ROOT)
    - nombre de archivo (basename)
    """
    rel_index = {}
    base_index = defaultdict(list)

    for dirpath, _, filenames in os.walk(root):
        for fn in filenames:
            src = os.path.join(dirpath, fn)
            rel = os.path.relpath(src, root)
            rel_norm = rel.replace("\\", "/")
            rel_index[rel_norm] = src
            base_index[fn].append(src)

    return rel_index, base_index

def normalize_path(p):
    p = (p or "").strip().replace("\\", "/")
    # Si viene una ruta absoluta tipo /home/gperalta/labeling_app/src/...
    # o /home/gperalta/labeling_app/src/data/...
    for prefix in [
        "/home/gperalta/labeling_app/src/",
        "/home/gperalta/labeling_app/src/data/",
        "/home/gperalta/labeling_app/",
    ]:
        if p.startswith(prefix):
            p = p[len(prefix):]
    # Si aún es absoluta, nos quedamos con el basename
    if p.startswith("/"):
        p = os.path.basename(p)
    return p

def main():
    os.makedirs(DST_ROOT, exist_ok=True)

    delim = sniff_delimiter(CSV_PATH)
    print(f"Usando delimitador detectado: {delim!r}")

    rel_index, base_index = build_index(SRC_ROOT)
    print(f"Indexadas {len(rel_index)} rutas bajo {SRC_ROOT}")

    copied = 0
    missing = 0
    ambiguous = 0

    seen = set()

    with open(CSV_PATH, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=delim)
        if "path" not in reader.fieldnames:
            raise SystemExit(f"❌ No existe columna 'path'. Columnas: {reader.fieldnames}")

        for row in reader:
            raw = row["path"]
            key = normalize_path(raw)

            if not key or key in seen:
                continue
            seen.add(key)

            # 1) intento por ruta relativa exacta
            src = rel_index.get(key)

            # 2) si no, intento por basename
            if src is None:
                bn = os.path.basename(key)
                hits = base_index.get(bn, [])
                if len(hits) == 1:
                    src = hits[0]
                elif len(hits) > 1:
                    ambiguous += 1
                    print(f"⚠️ Ambiguo (múltiples archivos con el mismo nombre): {bn}")
                    for h in hits[:5]:
                        print(f"   - {h}")
                    if len(hits) > 5:
                        print("   - ...")
                    continue

            if src is None or not os.path.exists(src):
                missing += 1
                print(f"❌ No encontrado en dataset: {raw}  -> normalizado: {key}")
                continue

            # Copiamos manteniendo la estructura relativa si calza, si no solo por basename
            # (si key contiene subcarpetas, se respetan)
            dst = os.path.join(DST_ROOT, key)
            os.makedirs(os.path.dirname(dst), exist_ok=True)

            shutil.copy2(src, dst)
            copied += 1

    print("\n=== RESUMEN ===")
    print(f"✅ Copiadas:   {copied}")
    print(f"❌ Faltantes:  {missing}")
    print(f"⚠️ Ambiguas:   {ambiguous}")
    print(f"📦 Destino:    {DST_ROOT}")

if __name__ == "__main__":
    main()