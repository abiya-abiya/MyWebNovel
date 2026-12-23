#!/usr/bin/env bash
# Saves the database, the proof files and the pictures into one folder. Run it once a day, for example with cron:
#   0 3 * * *  /path/to/MyWebNovel/scripts/backup.sh /path/to/backups
# Copy the folder to another computer too: a backup on the same disk is lost together with the disk.
set -euo pipefail
umask 077 # The backup holds emails and documents. Only you may read it.

folder=${1:?Say where to keep the backups, for example: scripts/backup.sh ~/mywebnovel-backups}
mkdir -p "$folder"
folder=$(realpath "$folder")
cd "$(dirname "$0")/.."
name=$(date +%Y-%m-%d_%H-%M-%S)
work=$folder/$name.unfinished

mkdir "$work"
docker compose exec -T db sh -c 'pg_dump --username="$POSTGRES_USER" --format=custom "$POSTGRES_DB"' > "$work/database.dump"
# The files come after the database, so every file that the database names is here.
mkdir -p backend/private backend/media
tar --create --gzip --file "$work/files.tar.gz" --directory backend private media
mv "$work" "$folder/$name" # Only a complete backup gets its real name.

# Keep 14 days. The privacy page promises this number.
find "$folder" -mindepth 1 -maxdepth 1 -type d -name '20??-??-??_??-??-??*' -mtime +14 -exec rm -r {} +
echo "Saved in $folder/$name"
