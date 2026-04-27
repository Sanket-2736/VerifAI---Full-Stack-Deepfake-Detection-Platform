FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV DISPLAY=:99

RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium-browser \
    xvfb \
    x11vnc \
    novnc \
    websockify \
    wget \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -s /bin/bash browseruser

USER browseruser
WORKDIR /home/browseruser

EXPOSE 6080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD wget -qO- http://127.0.0.1:6080/ >/dev/null 2>&1 || exit 1

CMD ["bash", "-lc", "Xvfb :99 -screen 0 1280x720x24 -nolisten tcp & x11vnc -display :99 -forever -shared -rfbport 5900 -nopw & /usr/share/novnc/utils/novnc_proxy --vnc 127.0.0.1:5900 --listen 6080"]
