########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
#########################################################################

#########################################################################
# Create a Node container which will be used to build the JS components
# and clean up the web/ source code
#########################################################################

FROM alpine:latest AS app-builder

RUN apk add --no-cache \
    autoconf \
    automake \
    bash \
    cmake \
    g++ \
    git \
    libc6-compat \
    libjpeg-turbo-dev \
    libpng-dev \
    libtool \
    make \
    nasm \
    nodejs \
    npm \
    python3 \
    yarn \
    zlib-dev

# webpack.config.js runs ../tools/refresh_ddn.py from web/ (repo-root layout).
COPY tools/refresh_ddn.py /cdeadmin/tools/refresh_ddn.py
COPY tools/dependency_patches/ /cdeadmin/tools/dependency_patches/
COPY tools/development/docker/prepare_ddn.py /cdeadmin/tools/development/docker/prepare_ddn.py
COPY tools/development/drawing_kernel.py /cdeadmin/tools/development/drawing_kernel.py
COPY tools/native/drawing_kernel/ /cdeadmin/tools/native/drawing_kernel/
# Create the CDEadmin build directory and copy the source into it.
COPY web /cdeadmin/web
# The compiled part of the diagram drawing; it needs libstdc++ in the final image.
RUN python3 /cdeadmin/tools/development/drawing_kernel.py /tmp/drawing
WORKDIR /cdeadmin/web

# Build the JS vendor code in the app-builder, and then remove the vendor source.
ENV SCRATCHROBIN_DDN_SOURCE=/cdeadmin/ddn-source
ENV SCRATCHROBIN_DDN_WORK=/cdeadmin/ddn-intake
RUN python3 /cdeadmin/tools/development/docker/prepare_ddn.py /cdeadmin/ddn-source
RUN --mount=type=bind,source=.git,target=/cdeadmin/.git \
    --mount=type=tmpfs,target=node_modules \
    --mount=type=tmpfs,target=pgadmin/static/js/generated/.cache \
    export CPPFLAGS="-DPNG_ARM_NEON_OPT=0" && \
    npm install -g corepack && \
    corepack enable && \
    yarn install && \
    yarn run bundle && \
    rm -rf yarn.lock \
           package.json \
           .[^.]* \
           babel.cfg \
           webpack.* \
           jest.config.js \
           babel.*

#########################################################################
# Next, create the base environment for Python
#########################################################################

FROM python:3.14-alpine AS env-builder

# Install dependencies
RUN apk add --no-cache \
        make && \
    apk add --no-cache --virtual build-deps \
        build-base \
        git \
        openssl-dev \
        libffi-dev \
        postgresql-dev \
        krb5-dev \
        rust \
        cargo \
        zlib-dev \
        libjpeg-turbo-dev \
        libpng-dev
COPY requirements.txt /
COPY tools/cdeadmin_build_postgresql_parser.py tools/install_postgresql_parser.py /build/postgresql-parser/tools/
COPY tools/driver_patches/pglast-8.5-native-options.patch /build/postgresql-parser/tools/driver_patches/
RUN python3 -m venv --system-site-packages --without-pip /venv && \
    /venv/bin/python3 -m pip install --no-cache-dir -r requirements.txt && \
    /venv/bin/python3 -B /build/postgresql-parser/tools/install_postgresql_parser.py --output /tmp/postgresql-parser && \
    rm -rf /tmp/postgresql-parser /tmp/postgresql-parser-downloads /build/postgresql-parser && \
    apk del --no-cache build-deps

#########################################################################
# Now, create a documentation build container for the Sphinx docs
#########################################################################

FROM env-builder AS docs-builder

# Install Sphinx
RUN /venv/bin/python3 -m pip install --no-cache-dir sphinx
RUN /venv/bin/python3 -m pip install --no-cache-dir sphinxcontrib-youtube

# Copy the docs from the local tree. Explicitly remove any existing builds that
# may be present
COPY docs /cdeadmin/docs
COPY web /cdeadmin/web
RUN rm -rf /cdeadmin/docs/en_US/_build

# Build the docs
RUN LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8 /venv/bin/sphinx-build /cdeadmin/docs/en_US /cdeadmin/docs/en_US/_build/html

# Cleanup unwanted files
RUN rm -rf /cdeadmin/docs/en_US/_build/html/.doctrees
RUN rm -rf /cdeadmin/docs/en_US/_build/html/_sources
RUN rm -rf /cdeadmin/docs/en_US/_build/html/_static/*.png

#########################################################################
# Create additional builders to get all of the PostgreSQL utilities
#########################################################################

FROM postgres:13-alpine AS pg13-builder
FROM postgres:14-alpine AS pg14-builder
FROM postgres:15-alpine AS pg15-builder
FROM postgres:16-alpine AS pg16-builder
FROM postgres:17-alpine AS pg17-builder
FROM postgres:18-alpine AS pg18-builder

FROM alpine:latest AS tool-builder

# Copy the PG binaries
COPY --from=pg13-builder /usr/local/bin/pg_dump /usr/local/pgsql/pgsql-13/
COPY --from=pg13-builder /usr/local/bin/pg_dumpall /usr/local/pgsql/pgsql-13/
COPY --from=pg13-builder /usr/local/bin/pg_restore /usr/local/pgsql/pgsql-13/
COPY --from=pg13-builder /usr/local/bin/psql /usr/local/pgsql/pgsql-13/

COPY --from=pg14-builder /usr/local/bin/pg_dump /usr/local/pgsql/pgsql-14/
COPY --from=pg14-builder /usr/local/bin/pg_dumpall /usr/local/pgsql/pgsql-14/
COPY --from=pg14-builder /usr/local/bin/pg_restore /usr/local/pgsql/pgsql-14/
COPY --from=pg14-builder /usr/local/bin/psql /usr/local/pgsql/pgsql-14/

COPY --from=pg15-builder /usr/local/bin/pg_dump /usr/local/pgsql/pgsql-15/
COPY --from=pg15-builder /usr/local/bin/pg_dumpall /usr/local/pgsql/pgsql-15/
COPY --from=pg15-builder /usr/local/bin/pg_restore /usr/local/pgsql/pgsql-15/
COPY --from=pg15-builder /usr/local/bin/psql /usr/local/pgsql/pgsql-15/

COPY --from=pg16-builder /usr/local/bin/pg_dump /usr/local/pgsql/pgsql-16/
COPY --from=pg16-builder /usr/local/bin/pg_dumpall /usr/local/pgsql/pgsql-16/
COPY --from=pg16-builder /usr/local/bin/pg_restore /usr/local/pgsql/pgsql-16/
COPY --from=pg16-builder /usr/local/bin/psql /usr/local/pgsql/pgsql-16/

COPY --from=pg17-builder /usr/local/bin/pg_dump /usr/local/pgsql/pgsql-17/
COPY --from=pg17-builder /usr/local/bin/pg_dumpall /usr/local/pgsql/pgsql-17/
COPY --from=pg17-builder /usr/local/bin/pg_restore /usr/local/pgsql/pgsql-17/
COPY --from=pg17-builder /usr/local/bin/psql /usr/local/pgsql/pgsql-17/

COPY --from=pg18-builder /usr/local/bin/pg_dump /usr/local/pgsql/pgsql-18/
COPY --from=pg18-builder /usr/local/bin/pg_dumpall /usr/local/pgsql/pgsql-18/
COPY --from=pg18-builder /usr/local/bin/pg_restore /usr/local/pgsql/pgsql-18/
COPY --from=pg18-builder /usr/local/bin/psql /usr/local/pgsql/pgsql-18/

#########################################################################
# Assemble everything into the final container.
#########################################################################

FROM python:3.14-alpine

# Install runtime dependencies
RUN apk update && apk upgrade && \
    apk add \
        bash \
        postfix \
        krb5-libs \
        libcurl \
        libjpeg-turbo \
        libstdc++ \
        shadow \
        sudo \
        tzdata \
        libedit \
        libldap \
        libcap \
        su-exec && \
    rm -rf /var/cache/apk/*

# Copy in the Python packages
COPY --from=env-builder /venv /venv

# Copy in the tools
COPY --from=tool-builder /usr/local/pgsql /usr/local/
COPY --from=pg18-builder /usr/local/lib/libpq.so.5.18 /usr/local/lib/libpq-oauth-18.so /usr/lib/liblz4.so.1.10.0 /usr/lib/

RUN ln -s libpq.so.5.18 /usr/lib/libpq.so.5 && \
    ln -s libpq.so.5.18 /usr/lib/libpq.so && \
    ln -s liblz4.so.1.10.0 /usr/lib/liblz4.so.1

WORKDIR /cdeadmin
ENV PYTHONPATH=/cdeadmin

# Copy in the code and docs
COPY --from=app-builder /cdeadmin/web /cdeadmin
COPY --from=docs-builder /cdeadmin/docs/en_US/_build/html/ /cdeadmin/docs
COPY pkg/docker/run_cdeadmin.py pkg/docker/gunicorn_config.py /cdeadmin/
COPY pkg/docker/entrypoint.sh /entrypoint.sh

# License files
COPY LICENSE NOTICE /cdeadmin/

# Configure everything in one RUN step
RUN /venv/bin/python3 -m pip install --no-cache-dir gunicorn==23.0.0 && \
    find / -type d -name '__pycache__' -exec rm -rf {} + && \
    useradd -r -u 5050 -g root -s /sbin/nologin cdeadmin && \
    mkdir -p /run/cdeadmin /var/lib/cdeadmin && \
    chown cdeadmin:root /run/cdeadmin /var/lib/cdeadmin && \
    chmod g=u /run/cdeadmin /var/lib/cdeadmin && \
    touch /cdeadmin/config_distro.py && \
    chown cdeadmin:root /cdeadmin/config_distro.py && \
    chmod g=u /cdeadmin/config_distro.py && \
    chmod g=u /etc/passwd && \
    PYBIN="$(ls /usr/local/bin/python3.[0-9][0-9] 2>/dev/null | head -n1)" && \
    cp "$PYBIN" /usr/local/bin/python3-cap && \
    setcap CAP_NET_BIND_SERVICE=+eip /usr/local/bin/python3-cap && \
    ln -s /usr/local/bin/python3-cap /venv/bin/python3-cap && \
    echo "cdeadmin ALL = NOPASSWD: /usr/sbin/postfix start" > /etc/sudoers.d/postfix

USER 5050

# Finish up
VOLUME /var/lib/cdeadmin
EXPOSE 80 443

ENTRYPOINT ["/entrypoint.sh"]
