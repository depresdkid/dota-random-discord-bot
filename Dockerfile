FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    ZAPRET_DIR=/opt/zapret-linux

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
        bash \
        ca-certificates \
        curl \
        findutils \
        gawk \
        git \
        grep \
        iproute2 \
        iptables \
        libcap2-bin \
        nftables \
        procps \
        sed \
    && rm -rf /var/lib/apt/lists/*

ARG ZAPRET_LINUX_REPO=https://github.com/Sergeydigl3/zapret-discord-youtube-linux.git
ARG ZAPRET_LINUX_REV=69db771b527ba11ca71efe28728a7f9491eec352

RUN git clone "${ZAPRET_LINUX_REPO}" "${ZAPRET_DIR}" \
    && git -C "${ZAPRET_DIR}" checkout "${ZAPRET_LINUX_REV}" \
    && rm -rf "${ZAPRET_DIR}/.git" \
    && cd "${ZAPRET_DIR}" \
    && ./service.sh download-deps --default \
    && ./src/rename_bat.sh

RUN useradd --create-home --uid 1000 --shell /usr/sbin/nologin bot

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY bot.py randomizer.py inventory.py ./
COPY data ./data
COPY docker/entrypoint.sh /entrypoint.sh

RUN sed -i 's/\r$//' /entrypoint.sh \
    && chmod 755 /entrypoint.sh \
    && chown -R bot:bot /app

ENTRYPOINT ["/entrypoint.sh"]
CMD ["python", "bot.py"]
