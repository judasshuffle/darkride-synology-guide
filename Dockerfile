FROM ubuntu:24.04
ARG DARKRIDE_VERSION=1.1.5-beta
LABEL org.opencontainers.image.title="Darkride world server for Synology"
LABEL org.opencontainers.image.version="${DARKRIDE_VERSION}"
LABEL org.opencontainers.image.source="https://github.com/caitlynmeeks/darkride-interface"
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates python3 libfontconfig1 libglib2.0-0t64 libgl1 libegl1 \
    libdbus-1-3 libxkbcommon-x11-0 libxcb-icccm4 libxcb-image0 \
    libxcb-keysyms1 libxcb-render-util0 libxcb-xinerama0 libxcb-xinput0 \
    libxcb-xkb1 libnss3 libasound2t64 libharfbuzz0b libopengl0 \
    && rm -rf /var/lib/apt/lists/*
COPY server.AppDir /opt/darkride/server.AppDir
COPY run-server.sh /opt/darkride/run-server.sh
RUN chmod 0555 /opt/darkride/run-server.sh && \
    find /opt/darkride/server.AppDir -type d -exec chmod a+rx {} + && \
    find /opt/darkride/server.AppDir -type f -exec chmod a+r {} +
ENV LD_LIBRARY_PATH=/opt/darkride/server.AppDir/usr/lib \
    QT_QPA_PLATFORM=offscreen
WORKDIR /opt/darkride
USER 10001:10001
CMD ["bash", "/opt/darkride/run-server.sh"]
