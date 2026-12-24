FROM runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --ignore-installed "cryptography>=42.0.0" && \
    pip install --no-cache-dir -r /app/requirements.txt && \
    pip install --no-cache-dir --no-deps git+https://github.com/ai-forever/gigacheck.git && \
    python3 -c "from gigacheck.model.mistral_ai_detector import MistralAIDetectorForSequenceClassification; print('gigacheck import OK')"

ENV HF_HUB_ENABLE_HF_TRANSFER=1
ENV HF_HOME=/tmp/hf_cache
ENV PYTHONUNBUFFERED=1

COPY handler.py /app/handler.py

CMD ["python3", "-u", "/app/handler.py"]
