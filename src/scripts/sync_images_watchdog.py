#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sincronizador robusto de imágenes:
- Reconciliación completa al inicio y cada RESCAN_INTERVAL_SECONDS.
- Watchdog (inotify) para detectar cambios en <60s.
- Inserta nuevas, elimina huérfanas. Sin duplicados.
- Backoff si la DB no está lista.
"""

import os
import time
import logging
from pathlib import Path
from threading import Event, Thread

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

from models.database import DatabaseManager, Image

# Config logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

WATCH_DIR = Path(os.getenv("WATCH_DIR", "/app/data/words_cropped_raw"))
REL_PREFIX = os.getenv("RELATIVE_PREFIX", "data/words_cropped_raw")
RESCAN_INTERVAL = int(os.getenv("RESCAN_INTERVAL_SECONDS", "600"))
STARTUP_BACKOFF = int(os.getenv("STARTUP_BACKOFF_SECONDS", "2"))

def get_session():
    db = DatabaseManager()
    return db.get_session()

def list_disk_images() -> set[str]:
    if not WATCH_DIR.exists():
        logging.warning(f"📁 WATCH_DIR no existe: {WATCH_DIR}")
        return set()
    return {
        f"{REL_PREFIX}/{p.name}"
        for p in WATCH_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png")
    }

def reconcile_full():
    """Reconciliación completa: DB == disco."""
    tries = 0
    while True:
        try:
            session = get_session()
            try:
                disk = list_disk_images()
                db_paths = {img.image_path for img in session.query(Image).all()}

                # Agregar nuevos
                new_paths = disk - db_paths
                for path in sorted(new_paths):
                    session.add(Image(image_path=path, initial_ocr_text=""))
                    logging.info(f"➕ (full) {path}")

                # Eliminar huérfanos
                removed = db_paths - disk
                if removed:
                    session.query(Image).filter(Image.image_path.in_(removed)).delete(synchronize_session=False)
                    for path in sorted(removed):
                        logging.info(f"🗑️ (full) {path}")

                session.commit()
                return
            finally:
                session.close()
        except Exception as e:
            tries += 1
            wait = min(STARTUP_BACKOFF * tries, 30)
            logging.error(f"❌ reconcile_full error: {e} — reintento en {wait}s")
            time.sleep(wait)

class ImgHandler(FileSystemEventHandler):
    def on_any_event(self, event):
        # Cualquier cambio: alta/baja/rename -> reconciliación ligera
        try:
            session = get_session()
            try:
                disk = list_disk_images()
                db_paths = {img.image_path for img in session.query(Image).all()}

                # Agregar nuevos
                for path in (disk - db_paths):
                    session.add(Image(image_path=path, initial_ocr_text=""))
                    logging.info(f"➕ {path}")

                # Eliminar huérfanos
                removed = db_paths - disk
                if removed:
                    session.query(Image).filter(Image.image_path.in_(removed)).delete(synchronize_session=False)
                    for path in sorted(removed):
                        logging.info(f"🗑️ {path}")

                session.commit()
            finally:
                session.close()
        except Exception as e:
            logging.error(f"❌ sync event error: {e}")

def periodic_rescan(stop_event: Event):
    while not stop_event.wait(RESCAN_INTERVAL):
        logging.info("🔁 Re-scan periódico")
        reconcile_full()

def main():
    logging.info(f"🔄 Sync watchdog iniciado. Carpeta: {WATCH_DIR}")
    # 1) Reconciliación inmediata
    reconcile_full()

    # 2) Observador watchdog
    observer = Observer()
    handler = ImgHandler()
    observer.schedule(handler, str(WATCH_DIR), recursive=False)
    observer.start()

    # 3) Re-scan periódico de seguridad
    stop_event = Event()
    t = Thread(target=periodic_rescan, args=(stop_event,), daemon=True)
    t.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        stop_event.set()
        observer.stop()
    observer.join()

if __name__ == "__main__":
    main()