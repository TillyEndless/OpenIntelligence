FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends nodejs ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY integrations/xiaohongshu/requirements.txt /tmp/xhs-requirements.txt
RUN pip install --no-cache-dir -r /tmp/xhs-requirements.txt
COPY third_party/zhihu-toolkit /opt/zhihu-toolkit
RUN pip install --no-cache-dir /opt/zhihu-toolkit

COPY . /app
RUN mkdir -p /app/data

EXPOSE 8000
CMD ["uvicorn", "api_server:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
