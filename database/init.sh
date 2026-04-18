#!/bin/bash
# Cria os bancos necessários na inicialização do PostgreSQL
set -e

for db in evolution salgaderia; do
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<-EOSQL
        SELECT 'CREATE DATABASE "$db"'
        WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$db')
        \gexec
EOSQL
    echo "Banco '$db' verificado/criado."
done
