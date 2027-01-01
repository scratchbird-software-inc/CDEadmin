#!/usr/bin/env bash
# The Python that goes inside the stand-alone program: a shared library, linked to the tracked SQLite, with no path of this computer in it.
# It is separate from the development Python in .native, which is not changed.    build_python.sh WORK
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd); work=$1; version=3.14.8; place=/opt/studio-python
sqlite=$root/tools/reference_engine_demos/runtime/sqlite-tracked/3.53.0
mkdir -p "$work/python-src" "$work/python-build"
tar -xf "$root/.native/downloads/Python-$version.tar.xz" -C "$work/python-src" --strip-components=1
cd "$work/python-build"
# PROFILE=release adds the slow optimisations; a trial build does without them.
extra=(); [ "${PROFILE:-trial}" = release ] && extra=(--enable-optimizations --with-lto)
"$work/python-src/configure" -q --prefix=$place --enable-shared --without-ensurepip --disable-test-modules --enable-loadable-sqlite-extensions "${extra[@]}" \
  CFLAGS="-ffile-prefix-map=$work=. -ffile-prefix-map=$root=." LIBSQLITE3_CFLAGS="-I$sqlite/include" LIBSQLITE3_LIBS="-L$sqlite/lib -lsqlite3"
export LD_LIBRARY_PATH=$sqlite/lib
make -s -j"${JOBS:-8}"; make -s install DESTDIR="$work/stage"
grep -rlIF -e "$work" -e "$root" "$work/stage" | xargs -r sed -i -e "s#$work#/build#g" -e "s#$sqlite#$place#g" -e "s#$root#/source#g"
echo built
