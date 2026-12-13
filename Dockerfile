FROM python:3.11-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FORMULAB_DB_PATH=/data/formulab.sqlite3
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --system --create-home formulab \
    && mkdir /data \
    && chown formulab /data

FROM base AS verification
COPY . .
RUN pip install --no-cache-dir -r requirements-dev.txt \
    && python -m pytest -q \
    && touch /verified

FROM base AS runtime
COPY --from=verification /verified /verified
COPY . .
USER formulab
EXPOSE 8080
CMD ["sh", "-c", "exec python -m streamlit run app.py --server.address=0.0.0.0 --server.port=${PORT:-8080} --server.headless=true"]
