FROM mcr.microsoft.com/dotnet/sdk:8.0-bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive \
    DOTNET_CLI_UI_LANGUAGE=en \
    LANG=zh_CN.UTF-8 \
    LC_ALL=zh_CN.UTF-8 \
    LANGUAGE=zh_CN:zh \
    PYTHONUTF8=1 \
    SOFTWARE_COPYRIGHT_SKILL=/skills/software-copyright-materials

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        bash \
        ca-certificates \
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

WORKDIR /workspace

ENTRYPOINT ["softcopyright-entrypoint"]
CMD ["bash"]
