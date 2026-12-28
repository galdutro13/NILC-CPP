FROM python:3.12-slim-trixie AS base
RUN sed -i "s#http://deb#https://deb#g" /etc/apt/sources.list.d/debian.sources

FROM base AS compiler
RUN apt-get update && apt-get install --no-install-recommends -y g++ binutils

FROM base AS emulator
# The guest needs only a Debian kernel and the tests. Extract it without
# installing it on the container host or creating any block devices.
RUN set -eu; \
    if [ "$(dpkg --print-architecture)" != amd64 ]; then dpkg --add-architecture amd64; fi; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install --no-install-recommends -y \
        bochs bochs-term bochsbios vgabios genisoimage isolinux syslinux-common; \
    mkdir -p /vm/guest /vm/work; cd /vm/work; \
    kernel=$(apt-cache depends linux-image-cloud-amd64:amd64 | sed -n 's/^ *Depends: \(linux-image-[0-9.][^: ]*\).*$/\1/p'|head -1); \
    test -n "$kernel"; apt-get download "$kernel:amd64"; \
    sha256sum *.deb; dpkg-deb -x linux-image-*.deb /vm/guest; \
    dpkg-query -W bochs bochs-term bochsbios vgabios isolinux syslinux-common
WORKDIR /vm/run
