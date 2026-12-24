FROM python:3.13-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY static static
COPY samples samples
RUN useradd --no-create-home web
USER web
ENV PORT=8000
EXPOSE 8000
# One worker only: results are kept in memory.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port $PORT"]
