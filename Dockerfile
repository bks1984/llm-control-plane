FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY config config
COPY data data
RUN useradd -m runner && mkdir /var/ledger && chown runner /var/ledger
USER runner
ENV LEDGER_PATH=/var/ledger/ledger.db
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
