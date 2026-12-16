#!/bin/sh
# Container entry point. With LITESTREAM_REPLICA set, restore the database from
# the replica (first start after a deploy or idle shutdown), then run the app
# under Litestream so every change is copied back. Without it, run the app alone.
set -e
DB=/home/user/app/data/inspections.db
mkdir -p "$(dirname "$DB")"
if [ -n "$LITESTREAM_REPLICA" ]; then
  litestream restore -config litestream.yml -if-db-not-exists -if-replica-exists "$DB"
  exec litestream replicate -config litestream.yml -exec "python app.py --no-browser"
fi
exec python app.py --no-browser
