#!/usr/bin/env bash
# Puts a backup into a NEW database and a NEW folder. It never changes the ones that the site uses now.
set -euo pipefail
umask 077

usage="Example: scripts/restore.sh ~/mywebnovel-backups/2026-01-31_03-00-00 mywebnovel_restored"
backup=$(realpath "${1:?$usage}")
database=${2:?$usage}
[[ $database =~ ^[a-z][a-z0-9_]*$ ]] || { echo "Use only a-z, 0-9 and _ in the name of the database."; exit 1; }
cd "$(dirname "$0")/.."
files=$backup/restored-files

mkdir "$files" # Stops here when this backup was already restored.
# createdb stops when the database exists.
docker compose exec -T -e NAME="$database" db sh -c 'createdb --username="$POSTGRES_USER" "$NAME"'
docker compose exec -T -e NAME="$database" db sh -c \
  'pg_restore --username="$POSTGRES_USER" --dbname="$NAME" --exit-on-error --single-transaction' < "$backup/database.dump"
tar --extract --gzip --file "$backup/files.tar.gz" --directory "$files"

echo "The database is in $database. The files are in $files."
echo "To use them: stop the site, write the new database name into DATABASE_URL in backend/.env,"
echo "and copy private and media from that folder into backend."
