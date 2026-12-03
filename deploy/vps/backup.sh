#!/usr/bin/env bash

set -euo pipefail
umask 077
directory="/var/backups/krasny-stul/$(date +%F-%H%M%S)"
install -d -m 700 "$directory"
systemctl stop krasny-stul
trap 'systemctl start krasny-stul' EXIT
runuser -u postgres -- pg_dump -Fc furniture_store > "$directory/furniture_store.dump"
tar -czf "$directory/uploads.tar.gz" -C /srv/project/frontend/static uploads
install -m 600 /etc/krasny-stul/environment "$directory/environment"
systemctl start krasny-stul
trap - EXIT
pg_restore --list "$directory/furniture_store.dump" > "$directory/contents.txt"
printf 'Backup created in %s\n' "$directory"
