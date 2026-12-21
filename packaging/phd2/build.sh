#!/bin/sh
# Build Indica's PHD2 as arm64 .deb packages for Raspberry Pi OS (Debian trixie), in a Debian
# container. Output: packaging/out/phd2_<version>_arm64.deb (and phd2-dbgsym, for backtraces).
#
#   packaging/phd2/build.sh                        # the fork at the commit in packaging/phd2/source
#   PHD2_SRC=~/Projects/phd2 packaging/phd2/build.sh   # a local checkout, as it is (work in progress)
#
# PHD2's own Debian packaging (debian/ in the fork) is used. It builds against the system's
# libindi, which on trixie comes from Astroberry's repository (2.2.5; Debian's own is 1.9.9, too old
# for PHD2), set up in the container from system/apt/ like on the Pi.
# Run on an arm64 host (Apple Silicon Mac, arm64 CI runner) for native speed.
set -eu

repo="$(cd "$(dirname "$0")/../.." && pwd)"
# shellcheck source=packaging/phd2/source
. "$repo/packaging/phd2/source"
mkdir -p "$repo/packaging/out"

src_mount=""
if [ -n "${PHD2_SRC:-}" ]; then
  PHD2_SRC="$(cd "$PHD2_SRC" && pwd)"
  src_mount="-v $PHD2_SRC:/src:ro"
  echo "==> Building PHD2 $PHD2_VERSION from the local checkout $PHD2_SRC"
else
  echo "==> Building PHD2 $PHD2_VERSION from $PHD2_REPO at $PHD2_REF"
fi

# shellcheck disable=SC2086 # src_mount is empty or one -v option
docker run --rm --platform linux/arm64 \
  -v "$repo/packaging/out:/out" -v "$repo/system/apt:/apt:ro" $src_mount \
  -e PHD2_REPO="$PHD2_REPO" -e PHD2_REF="$PHD2_REF" -e PHD2_VERSION="$PHD2_VERSION" \
  -e LOCAL="${PHD2_SRC:+1}" \
  debian:trixie sh -euc '
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends ca-certificates git build-essential debhelper \
      devscripts fakeroot cmake gettext >/dev/null
    # libindi-dev from Astroberry (HTTPS: needs ca-certificates first), and nothing else from it.
    install -D -m 644 /apt/astroberry.asc /etc/apt/keyrings/astroberry.asc
    install -m 644 /apt/astroberry.sources /etc/apt/sources.list.d/astroberry.sources
    printf "%s\n" "Package: *" "Pin: origin astroberry.io" "Pin-Priority: -1" "" \
      "Package: libindi-dev libindi1 libindi-data indi-bin" "Pin: origin astroberry.io" "Pin-Priority: 1001" \
      > /etc/apt/preferences.d/indica-astroberry
    apt-get update -qq

    if [ -n "$LOCAL" ]; then
      mkdir -p /build && cp -a /src /build/phd2
      rm -rf /build/phd2/obj-* /build/phd2/debian/phd2 /build/phd2/debian/.debhelper
    else
      git init -q /build/phd2 && cd /build/phd2
      git fetch -q --depth 1 "$PHD2_REPO" "$PHD2_REF" && git checkout -q FETCH_HEAD
    fi
    cd /build/phd2
    # PHD2 updates debian/ at releases; on master it may still list README.txt, renamed README.md.
    if [ ! -e README.txt ] && grep -qx README.txt debian/docs; then
      sed -i "s/^README.txt$/README.md/" debian/docs
    fi
    # Show the full version in PHD2 itself too (title bar, About, logs, the API Version event), not
    # only on the package. PHD2_VERSION must extend the version in the source.
    base=$(sed -n "s/^#define PHDVERSION _T(\"\(.*\)\").*/\1/p" src/phd.h)
    sub=$(sed -n "s/^#define PHDSUBVER _T(\"\(.*\)\").*/\1/p" src/phd.h)
    case "$base$sub" in "") echo "no version found in src/phd.h" >&2; exit 1 ;; esac
    case "$PHD2_VERSION" in
      "$base$sub"|"$base$sub+"*) ;;
      *) echo "PHD2_VERSION $PHD2_VERSION does not match the source, $base$sub" >&2; exit 1 ;;
    esac
    sed -i "s/^#define PHDSUBVER .*/#define PHDSUBVER _T(\"${PHD2_VERSION#"$base"}\")/" src/phd.h
    apt-get build-dep -y -qq --no-install-recommends . >/dev/null

    note="Indica build of $PHD2_REPO at $PHD2_REF."
    [ -n "$LOCAL" ] && note="Indica build from a local checkout (work in progress)."
    DEBEMAIL="indica@localhost" DEBFULLNAME="Indica build" \
      dch --newversion "$PHD2_VERSION" --distribution trixie --force-distribution "$note"
    # One compile job per 1.5 GB of memory (one per CPU can exhaust a Docker VM).
    jobs=$(awk -v cpus="$(nproc)" "/MemTotal/ { j = int(\$2 / 1572864); if (j > cpus) j = cpus; if (j < 1) j = 1; print j }" /proc/meminfo)
    dpkg-buildpackage -b -us -uc -j"$jobs" >/out/phd2-build.log 2>&1 || { tail -30 /out/phd2-build.log; exit 1; }
    cp /build/phd2_*.deb /build/phd2-dbgsym_*.*deb /out/
    ls -l /out/phd2*
  '
