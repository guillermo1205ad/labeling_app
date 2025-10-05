#!/bin/bash
set -e

cd ~/labeling_app

echo "🔎 Verificando estado actual..."
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

echo ""
echo "📜 Mostrando últimos logs del contenedor labeling_app..."
docker logs labeling_app -n 40 || echo "⚠️ No se encontraron logs del contenedor labeling_app"

echo ""
echo "🛑 Deteniendo y limpiando contenedores, redes y huérfanos..."
docker compose -f docker/web_app/compose.yml \
               -f docker/postgres/compose.yml \
               -f docker/pgadmin/compose.yml \
               down --remove-orphans

echo ""
echo "🚀 Reconstruyendo y levantando todo el stack..."
docker compose -f docker/web_app/compose.yml \
               -f docker/postgres/compose.yml \
               -f docker/pgadmin/compose.yml \
               up -d --build

echo ""
echo "✅ Stack reiniciado. Estado actual:"
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"