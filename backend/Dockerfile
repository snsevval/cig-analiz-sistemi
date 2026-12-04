FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 TZ=Europe/Istanbul
WORKDIR /app

# SNOWPACK paketi kendi bağımlılıklarını apt üzerinden kurar (yalnızca x86_64)
COPY Snowpack-3.7.0-x86_64.deb /tmp/snowpack.deb
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        python3 python3-pip tzdata libgomp1 fonts-liberation /tmp/snowpack.deb \
    && rm -rf /var/lib/apt/lists/* /tmp/snowpack.deb \
    && ldconfig

COPY requirements.txt .
RUN pip3 install --no-cache-dir --break-system-packages -r requirements.txt

COPY . .
RUN mkdir -p input2 output2 reports cfgfiles debug_outputs

EXPOSE 5001
# Analiz sonuçları bellekte tutulduğu için tek worker ile çalışmalı
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "5001"]
