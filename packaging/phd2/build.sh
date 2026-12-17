#!/bin/sh
# Build PHD2 as an arm64 .deb for Raspberry Pi OS (Debian trixie), unmodified from the official
# release tag, in a Debian container. Output: packaging/out/phd2_<version>_arm64.deb
#
#   packaging/phd2/build.sh [tag]        # default: the tag below
#
# Run on an arm64 host (Apple Silicon Mac, arm64 CI runner) for native speed; elsewhere Docker
# emulates arm64 (slow).
#
# PHD2's own Debian packaging (debian/ in its repository) is used as is, except for INDI:
# Debian trixie's libindi is 1.9.9 and PHD2 needs >= 2.0, so PHD2 builds the INDI client library
# it pins (v2.1.6 for PHD2 2.6.14) and links it statically, instead of using the system's
# (USE_SYSTEM_LIBINDI=0, libindi-dev dropped from the build dependencies, and the bundled INDI
# built before PHD2 to avoid a race in parallel builds).
set -eu

tag="${1:-v2.6.14}"
suffix="1indica1"
repo="$(cd "$(dirname "$0")/../.." && pwd)"
mkdir -p "$repo/packaging/out"

docker run --rm --platform linux/arm64 \
  -v "$repo/packaging/out:/out" \
  -e TAG="$tag" -e SUFFIX="$suffix" \
  debian:trixie sh -euc '
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends \
      ca-certificates git build-essential debhelper devscripts fakeroot cmake gettext \
      libwxgtk3.2-dev libcfitsio-dev libopencv-dev libusb-1.0-0-dev libudev-dev libv4l-dev \
      libnova-dev libcurl4-gnutls-dev libeigen3-dev libgtest-dev zlib1g-dev >/dev/null

    git clone -q --depth 1 --branch "$TAG" https://github.com/OpenPHDGuiding/phd2.git /build/phd2
    cd /build/phd2
    sed -i "s/-DUSE_SYSTEM_LIBINDI=1/-DUSE_SYSTEM_LIBINDI=0/" debian/rules
    grep -q "USE_SYSTEM_LIBINDI=0" debian/rules
    sed -i "s/, libindi-dev (>= 2.0)//" debian/control
    if grep -q libindi-dev debian/control; then echo "libindi-dev still required" >&2; exit 1; fi
    # The phd2 target does not depend on the bundled INDI build, so a parallel make compiles
    # PHD2 before INDI'\''s headers are installed. Build INDI first.
    printf "\noverride_dh_auto_build:\n\tdh_auto_build -- indi\n\tdh_auto_build\n" >> debian/rules

    upstream=$(dpkg-parsechangelog -S Version)
    DEBEMAIL="indica@localhost" DEBFULLNAME="Indica build" \
      dch --newversion "${upstream}-${SUFFIX}" --distribution trixie --force-distribution \
        "Built for Indica from the official ${TAG} tag, with the bundled INDI client library."
    dpkg-buildpackage -b -us -uc -j"$(nproc)" >/out/phd2-build.log 2>&1 || { tail -30 /out/phd2-build.log; exit 1; }
    cp /build/phd2_*.deb /build/phd2-dbgsym_*.*deb /out/
    ls -l /out
  '
