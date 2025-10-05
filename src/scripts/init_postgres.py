import os
import importlib.util

# Ruta correcta a database.py
DATABASE_PATH = "/app/models/database.py"

# Carga dinámica del módulo database
spec = importlib.util.spec_from_file_location("database", DATABASE_PATH)
database = importlib.util.module_from_spec(spec)
spec.loader.exec_module(database)

DatabaseManager = database.DatabaseManager
User = database.User


def main():
    db = DatabaseManager()
    print("🔧 Creando tablas en la base de datos...")
    db.create_tables()

    # Ahora usa el método mejorado que ya lee las variables de entorno
    db.init_admin_user()

    # Mostrar usuarios
    session = db.get_session()
    try:
        users = session.query(User).all()
        print("📋 Usuarios en la base de datos:")
        for u in users:
            print(f" - ID={u.id}, username={u.username}, role={u.role}")
    finally:
        session.close()

    print("✅ Base de datos inicializada correctamente en Postgres")


if __name__ == "__main__":
    main()