FROM python:3.11-slim

# Non-root user required by Hugging Face Spaces
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=7860

WORKDIR $HOME/app

# Copy zero-dependency Python backend, vendored offline frontend, docs & flagship 3D models
COPY --chown=user:user server.py indexer.py global_banks.py preload.py ./
COPY --chown=user:user static ./static
COPY --chown=user:user data/catalog.json data/emage_assays.tsv.gz ./data/
COPY --chown=user:user data/thumbs ./data/thumbs
COPY --chown=user:user data/models/00000000-0000-4000-8000-000000000001 ./data/models/00000000-0000-4000-8000-000000000001
COPY --chown=user:user data/models/00000000-0000-4000-8000-000000000002 ./data/models/00000000-0000-4000-8000-000000000002
COPY --chown=user:user data/models/00000000-0000-4000-8000-000000000003 ./data/models/00000000-0000-4000-8000-000000000003
COPY --chown=user:user data/models/00000000-0000-4000-8000-000000000004 ./data/models/00000000-0000-4000-8000-000000000004
COPY --chown=user:user data/models/00000000-0000-4000-8000-000000000005 ./data/models/00000000-0000-4000-8000-000000000005
COPY --chown=user:user data/models/00000000-0000-4000-8000-000000000006 ./data/models/00000000-0000-4000-8000-000000000006
COPY --chown=user:user data/models/00000000-0000-4000-8000-000000000007 ./data/models/00000000-0000-4000-8000-000000000007
COPY --chown=user:user data/models/00000000-0000-4000-8000-000000000147 ./data/models/00000000-0000-4000-8000-000000000147

EXPOSE 7860

CMD ["python3", "server.py", "--host", "0.0.0.0", "--port", "7860"]
