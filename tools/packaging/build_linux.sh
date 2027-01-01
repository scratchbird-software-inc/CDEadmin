#!/usr/bin/env bash
# Makes the stand-alone Linux program in WORK/dist/studio.    build_linux.sh WORK
# The Python for it is made first with build_python.sh WORK.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd); work=$(realpath "$1"); python=$work/stage/opt/studio-python
export LD_LIBRARY_PATH=$python/lib:$root/tools/reference_engine_demos/runtime/sqlite-tracked/3.53.0/lib PYTHONHOME=$python PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
export PYTHONPATH=$work/tools:${SITE_PACKAGES:-$root/.venv/lib/python3.14/site-packages} PYINSTALLER_CONFIG_DIR=$work/cache
[ -d "$work/tools/PyInstaller" ] || env -u LD_LIBRARY_PATH -u PYTHONHOME -u PYTHONPATH "$root/.venv/bin/python" -m pip install -q --target "$work/tools" 'pyinstaller==6.22.3'
rm -rf "$work/dist/studio"
"$python/bin/python3.14" -m PyInstaller --noconfirm --log-level WARN --distpath "$work/dist" --workpath "$work/pyinstaller" "$root/tools/packaging/studio.spec"
# The Firebird that keeps Studio's own settings and designs goes in whole and unchanged: its parts find each other by their places.
inside=$work/dist/studio/_internal
mkdir -p "$inside/firebird"
(cd "${FIREBIRD_RUNTIME:-$root/.devstate/firebird-runtime/5.0.4}" && cp -a lib plugins intl tzdata firebird.msg firebird.conf plugins.conf databases.conf IDPLicense.txt IPLicense.txt "$inside/firebird/")
# Firebird compares text with the ICU library. Not every Linux has it, so ours comes along.
icu=$(dirname "$(ldconfig -p | grep -oE '/[^ ]*/libicuuc\.so\.[0-9]+$' | sort -V | tail -1)")
for part in uc i18n data; do
  file=$(realpath "$icu/libicu$part.so".[0-9][0-9]); name=libicu$part.so; major=$(basename "$file" | grep -oE 'so\.[0-9]+' | cut -c4-)
  full=$(basename "$file"); cp "$file" "$inside/$full"; ln -sf "$full" "$inside/$name.$major"; ln -sf "$full" "$inside/$name"      # Firebird asks for the full version first
done
cp "/usr/share/doc/libicu$major/copyright" "$inside/licences/ICU.txt"
cp "$work/python-src/LICENSE" "$inside/licences/Python.txt"
strip --strip-debug "$inside/libpython3.14.so.1.0"
# Compiled once here, so that no start has to do it. The program folder may be read-only.
"$python/bin/python3.14" -m compileall -q -j "${JOBS:-8}" --invalidation-mode unchecked-hash -s "$inside" "$inside/pgadmin" "$inside/migrations" "$inside"/*.py
du -sh "$work/dist/studio"
