# Print Dammit (2026-12-03). poppler-utils = pdftotext for the skills (stage 2). Python stdlib app + CUPS client tools (lp, lpstat, ipptool) that talk to pat's own CUPS.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends cups-client cups-ipp-utils poppler-utils \
 && rm -rf /var/lib/apt/lists/*
# pywebpush (+ cryptography, py-vapid): phone notifications for printer problems (push.py, 12-03)
RUN pip install --no-cache-dir "pywebpush==2.*"
WORKDIR /app
COPY app.py skills.py push.py career.py /app/
COPY static /app/static
USER 1000:1000
CMD ["python", "/app/app.py"]
