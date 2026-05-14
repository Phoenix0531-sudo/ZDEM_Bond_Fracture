FROM mcr.microsoft.com/dotnet/sdk:8.0-bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive \
    DOTNET_CLI_UI_LANGUAGE=en \
    LANG=zh_CN.UTF-8 \
    LC_ALL=zh_CN.UTF-8 \
    LANGUAGE=zh_CN:zh \
    PYTHONUTF8=1 \
    SOFTWARE_COPYRIGHT_SKILL=/skills/software-copyright-materials \
    PATENT_DISCLOSURE_SKILL=/skills/patent-disclosure-skill \
    PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium \
    PUPPETEER_SKIP_DOWNLOAD=true \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        bash \
        ca-certificates \
        chromium \
        curl \
        fontconfig \
        fonts-noto-cjk \
        fluxbox \
        git \
        libdbus-1-3 \
        libegl1 \
        libgl1 \
        libglib2.0-0 \
        libxkbcommon-x11-0 \
        libxcb-cursor0 \
        libxcb-icccm4 \
        libxcb-image0 \
        libxcb-keysyms1 \
        libxcb-randr0 \
        libxcb-render-util0 \
        libxcb-shape0 \
        libxcb-xinerama0 \
        locales \
        nodejs \
        npm \
        pandoc \
        python3 \
        python3-pip \
        python-is-python3 \
        python3-venv \
        sudo \
        unzip \
        novnc \
        websockify \
        x11vnc \
        xvfb \
        zip \
    && sed -i 's/# zh_CN.UTF-8 UTF-8/zh_CN.UTF-8 UTF-8/' /etc/locale.gen \
    && locale-gen zh_CN.UTF-8 \
    && fc-cache -f \
    && rm -rf /var/lib/apt/lists/*

COPY docker/softcopyright/entrypoint.sh /usr/local/bin/softcopyright-entrypoint
COPY docker/softcopyright/start-dev.sh /usr/local/bin/softcopyright-start-dev
RUN chmod +x /usr/local/bin/softcopyright-entrypoint
RUN chmod +x /usr/local/bin/softcopyright-start-dev

COPY requirements.txt /tmp/zdem-requirements.txt
RUN python3 -m pip install --no-cache-dir --break-system-packages \
        -r /tmp/zdem-requirements.txt

RUN python3 -m pip install --no-cache-dir --break-system-packages \
        python-docx>=1.1.0 \
        mammoth>=1.6.0 \
        python-pptx>=0.6.21 \
        playwright>=1.40.0 \
    && python3 -m playwright install chromium

RUN npm install -g @mermaid-js/mermaid-cli@11.4.0 \
    && printf '%s\n' \
        '{"executablePath":"/usr/bin/chromium","args":["--no-sandbox","--disable-setuid-sandbox"]}' \
        > /etc/puppeteer-no-sandbox.json \
    && mv /usr/local/bin/mmdc /usr/local/bin/mmdc-real \
    && printf '%s\n' \
        '#!/usr/bin/env bash' \
        'exec /usr/local/bin/mmdc-real -p /etc/puppeteer-no-sandbox.json "$@"' \
        > /usr/local/bin/mmdc \
    && chmod +x /usr/local/bin/mmdc

WORKDIR /workspace

ENTRYPOINT ["softcopyright-entrypoint"]
CMD ["bash"]
