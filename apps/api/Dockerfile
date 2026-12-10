FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get -o Acquire::Retries=5 update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core libass9 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
RUN pip install .
COPY alembic.ini ./alembic.ini
COPY app ./app
RUN groupadd --system --gid 10001 clipforge \
    && useradd --system --uid 10001 --gid clipforge --home-dir /home/clipforge --create-home clipforge \
    && mkdir -p /tmp/clipforge \
    && chown -R clipforge:clipforge /home/clipforge /tmp/clipforge \
    && chmod 1777 /tmp/clipforge
ENV HOME=/home/clipforge
USER clipforge
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
