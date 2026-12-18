#!/usr/bin/env bash
# Disposable PostgreSQL, MariaDB, MySQL and Firebird servers for the live test stage.
#
#   bash tools/development/live_engines.sh up      start the servers and prepare tools
#   source .devstate/live/env.sh                   export the CDEADMIN_* variables (written by 'up')
#   bash tools/development/live_engines.sh down     remove the servers and their state
#
# State lives in .devstate/live (git-ignored). The images are the pinned ones the
# demo uses; the containers are separate from the shared demo containers, so the
# tests may create and drop databases, roles and accounts freely. Host and server
# see the same directories at the same path, because several tests write a file
# on one side and read it on the other. Needs Docker and the images already pulled.
set -euo pipefail
root=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
state="$root/.devstate/live"
PG_IMAGE=postgres:18.3 MARIADB_IMAGE=mariadb:12.2.2 MYSQL_IMAGE=mysql:9.7.0 FIREBIRD_IMAGE=firebirdsql/firebird:5.0.4
FIREBIRD_SOURCE_URL=https://github.com/FirebirdSQL/firebird/releases/download/v5.0.4/Firebird-5.0.4.1812-0-source.tar.xz

wait_for() { for _ in $(seq 60); do "$@" >/dev/null 2>&1 && return 0; sleep 2; done; echo "timed out: $*" >&2; return 1; }

up() {
    mkdir -p "$state"/{pgfiles,pgts,fbdata,bin/lib,bin/yparser}
    chmod 777 "$state"/{pgfiles,pgts,fbdata}
    [[ -f "$state/pw" ]] || { python3 -c 'import secrets;print(secrets.token_hex(12))' > "$state/pw"; chmod 600 "$state/pw"; }
    local pw; pw=$(cat "$state/pw")
    down_containers
    docker run -d --name sr-live-pg -e POSTGRES_PASSWORD="$pw" -p 127.0.0.1:56001:5432 \
        -v "$state/pgfiles:$state/pgfiles" -v "$state/pgts:$state/pgts" "$PG_IMAGE" -c fsync=off -c max_prepared_transactions=5 >/dev/null
    # --log-bin=sr-owned: the management tests expect that log base name.
    docker run -d --name sr-live-mariadb -e MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1 -p 127.0.0.1:56002:3306 \
        "$MARIADB_IMAGE" --log-bin=sr-owned --binlog-format=ROW >/dev/null
    docker run -d --name sr-live-mysql -e MYSQL_ROOT_PASSWORD="$pw" -p 127.0.0.1:56003:3306 "$MYSQL_IMAGE" >/dev/null
    docker run -d --name sr-live-firebird -e FIREBIRD_ROOT_PASSWORD="$pw" -p 127.0.0.1:56004:3050 \
        -v "$state/fbdata:$state/fbdata" "$FIREBIRD_IMAGE" >/dev/null
    wait_for docker exec sr-live-pg pg_isready
    docker exec sr-live-pg chown postgres:postgres "$state/pgts"; docker exec sr-live-pg chmod 700 "$state/pgts"
    # The image starts a temporary server to initialise itself and answers on it before it is done;
    # creating accounts then makes its own root@% step fail and the container exit. Wait for the
    # end of the entrypoint's initialisation first.
    wait_for sh -c 'docker logs sr-live-mariadb 2>&1 | grep -q "init process done"'
    wait_for docker exec sr-live-mariadb mariadb -uroot -e 'select 1'
    # Two MariaDB accounts: the native-fixture tests connect as passwordless root
    # (and grant roles to root@%); the round-trip tests need a password account.
    docker exec sr-live-mariadb mariadb -uroot -e "CREATE DATABASE IF NOT EXISTS owned_management;
        CREATE USER IF NOT EXISTS 'root'@'%'; GRANT ALL ON *.* TO 'root'@'%' WITH GRANT OPTION;
        CREATE USER IF NOT EXISTS 'sr_admin'@'%' IDENTIFIED BY '$pw'; GRANT ALL ON *.* TO 'sr_admin'@'%' WITH GRANT OPTION"
    # MySQL 9 authenticates root with caching_sha2_password: over plain TCP (the tests disable TLS) the
    # first login is refused until one TLS login has filled the server's cache. Do that login here.
    wait_for docker exec sr-live-mysql mysql -uroot -p"$pw" -e 'select 1'
    docker exec sr-live-mysql mysql -uroot -p"$pw" -h127.0.0.1 --ssl-mode=REQUIRED -e 'select 1' >/dev/null
    prepare_tools
    write_env
    echo "Live engines are up. Use: source .devstate/live/env.sh"
}

prepare_tools() {
    local bin="$state/bin"
    # Native tools come out of the pinned images; their libraries sit beside them.
    docker cp sr-live-mariadb:/usr/bin/mariadb-binlog "$bin/mariadb-binlog"
    docker cp sr-live-mariadb:/usr/bin/mariadb-dump "$bin/mariadb-dump"
    docker cp sr-live-mariadb:/usr/bin/mariadb-upgrade "$bin/mariadb-upgrade"
    docker cp sr-live-mariadb:/usr/bin/mariadb "$bin/mariadb"
    docker cp sr-live-mysql:/usr/libexec/mysqlsh/mysqlbinlog "$bin/mysqlbinlog"
    # The server finds its extension libraries (plpgsql.so ...) relative to its own directory, so copy bin and lib together;
    # a bare copy of bin would load the host's own, differently versioned, libraries.
    rm -rf "$bin/pgbin" "$bin/pg18"; mkdir -p "$bin/pg18"
    docker cp sr-live-pg:/usr/lib/postgresql/18/bin "$bin/pg18/bin"; docker cp sr-live-pg:/usr/lib/postgresql/18/lib "$bin/pg18/lib"
    for lib in libicudata.so.76.1 libicui18n.so.76.1 libicuuc.so.76.1; do
        docker cp "sr-live-pg:/usr/lib/x86_64-linux-gnu/$lib" "$bin/lib/$lib"; ln -sf "$lib" "$bin/lib/${lib%.1}"
    done
    # The MySQL grammar library is loaded by a scrubbed-environment worker, so its
    # dependency must sit in the same directory (found through $ORIGIN).
    docker cp sr-live-mysql:/usr/lib/mysqlsh/yparser/mysql_9.7.so "$bin/yparser/mysql_9.7.so"
    docker cp sr-live-mysql:/usr/lib/mysqlsh/yparser/libmysql_deps.so "$bin/yparser/libmysql_deps.so"
    chmod +x "$bin"/mysqlbinlog "$bin"/mariadb*
    if [[ ! -d "$state/fbsrc/Firebird-5.0.4.1812-0-source" ]]; then
        mkdir -p "$state/fbsrc"
        curl -fsSL -o "$state/fbsrc/src.tar.xz" "$FIREBIRD_SOURCE_URL"
        tar -xf "$state/fbsrc/src.tar.xz" -C "$state/fbsrc"
    fi
}

write_env() {
    cat > "$state/env.sh" <<ENV
# Generated by live_engines.sh; do not edit.
_s="$state"
_pw=\$(cat "\$_s/pw")
export CDEADMIN_ROUNDTRIP_POSTGRESQL="{\"host\":\"127.0.0.1\",\"port\":56001,\"user\":\"postgres\",\"password\":\"\$_pw\",\"database\":\"postgres\",\"server_file_dir\":\"\$_s/pgfiles\",\"tablespace_dir\":\"\$_s/pgts\"}"
export CDEADMIN_POSTGRESQL_DROP_TEST="{\"host\":\"127.0.0.1\",\"port\":56001,\"user\":\"postgres\",\"password\":\"\$_pw\",\"dbname\":\"postgres\"}"
export CDEADMIN_POSTGRESQL_HOST_TOOL_TEST_BIN="\$_s/bin/pg18/bin"
export CDEADMIN_ROUNDTRIP_MARIADB="{\"host\":\"127.0.0.1\",\"port\":56002,\"user\":\"sr_admin\",\"password\":\"\$_pw\"}"
export CDEADMIN_ROUNDTRIP_MARIADB_BINLOG="\$CDEADMIN_ROUNDTRIP_MARIADB"
export CDEADMIN_MARIADB_FLAGS_TEST='{"host":"127.0.0.1","port":56002,"user":"root","password":"","database":"owned_management"}'
export CDEADMIN_MARIADB_MANAGEMENT_TEST="\$CDEADMIN_MARIADB_FLAGS_TEST"
export CDEADMIN_MARIADB_BINLOG_BINARY="\$_s/bin/mariadb-binlog"
export CDEADMIN_MYSQL_BINLOG_BINARY="\$_s/bin/mysqlbinlog"
export CDEADMIN_MYSQL_PARSER_LIBRARY="\$_s/bin/yparser/mysql_9.7.so"
export CDEADMIN_ROUNDTRIP_MYSQL="{\"host\":\"127.0.0.1\",\"port\":56003,\"user\":\"root\",\"password\":\"\$_pw\"}"
export CDEADMIN_ROUNDTRIP_FIREBIRD="{\"host\":\"127.0.0.1\",\"port\":56004,\"user\":\"SYSDBA\",\"password\":\"\$_pw\",\"database_root\":\"\$_s/fbdata\"}"
export CDEADMIN_FIREBIRD_SOURCE_ROOT="\$_s/fbsrc/Firebird-5.0.4.1812-0-source"
export LD_LIBRARY_PATH="\${LD_LIBRARY_PATH:+\$LD_LIBRARY_PATH:}\$_s/bin/lib"
export PATH="\$_s/bin:\$PATH"
unset _s _pw
ENV
}

down_containers() { docker rm -f sr-live-pg sr-live-mariadb sr-live-mysql sr-live-firebird >/dev/null 2>&1 || true; }
down() { down_containers; rm -rf "$state"; }

case "${1:-}" in
    up) up ;;
    down) down ;;
    *) echo "usage: live_engines.sh up|down" >&2; exit 2 ;;
esac
