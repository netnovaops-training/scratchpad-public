# docs-tools (12-22): document jobs for the family machines. Runs on the laptop (primary) and the NUC (backup).
FROM python:3.12-slim
RUN pip install --no-cache-dir "python-docx==1.*" "markitdown[pdf,docx,pptx,xlsx]" "markdown==3.*" && useradd -u 1000 -m docs
WORKDIR /app
COPY job.py make_docx.py /app/
USER docs
CMD ["sleep", "infinity"]
