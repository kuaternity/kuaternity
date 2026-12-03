FROM archlinux:latest

# Update system and install base build toolchain + X11/OpenGL dev headers.
# AGENTS.md lists libxscrnsaver; current Arch provides the same headers as libxss.
# curl/ca-certificates are required by scripts/fetch_sources.sh; perl is used by
# Qt 4 configure scripts and KDE4 generated build helpers.
RUN pacman -Syu --noconfirm && \
    pacman -S --noconfirm --needed \
    base-devel git cmake ninja python perl clang llvm pkgconf ccache mold ripgrep \
    ca-certificates curl wget sudo \
    xorg-server xorg-server-xephyr xorg-server-xvfb x11vnc xorg-xinit xterm \
    xorg-xset xorg-xsetroot xorg-xprop oxygen-icons \
    mesa libglvnd glu libxcb xcb-util xcb-util-image xcb-util-keysyms \
    xcb-util-renderutil xcb-util-wm libxcomposite libxrender libxfixes \
    libxdamage libxrandr libxcursor libxinerama libxtst libxss \
    libxext libxkbfile \
    dbus glib2 openssl zlib libpng libjpeg-turbo freetype2 fontconfig \
    harfbuzz icu libxml2 libxslt sqlite shared-mime-info \
    polkit udisks2 upower libcanberra pulseaudio pipewire-alsa \
    giflib libtiff jasper openexr bzip2 xz pcre && \
    pacman -Scc --noconfirm

# Apply custom x86-64-v2 and !debug makepkg configuration.
COPY docker/makepkg.conf /etc/makepkg.conf

# Create non-root builder user (UID 1000 matches the host bind mount owner).
RUN useradd -u 1000 -U -m -G wheel -s /bin/bash builder && \
    echo "builder ALL=(ALL) NOPASSWD: ALL" >> /etc/sudoers

# Create Kuaternity installation prefix & ccache directory.
RUN mkdir -p /opt/kuaternity /var/cache/ccache && \
    chown -R builder:builder /opt/kuaternity /var/cache/ccache

ENV CCACHE_DIR=/var/cache/ccache

USER builder
WORKDIR /workspace
