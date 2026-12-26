FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=config.settings.production \
    MEDIA_ROOT=/app/media PRIVATE_MEDIA_ROOT=/app/private_media
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libpq5 nginx gettext-base ffmpeg && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=app:app . .
# collectstatic needs a key at build time only; the real secret is injected at runtime.
RUN DJANGO_SECRET_KEY=build-only-placeholder-key-not-used-at-runtime-000000 DJANGO_ALLOWED_HOSTS=build USE_SQLITE=True \
    python manage.py collectstatic --noinput \
    && sed -i 's/\r$//' scripts/docker-entrypoint.sh && chmod +x scripts/docker-entrypoint.sh \
    && mkdir -p /app/media /app/private_media && chown -R app:app /app/media /app/private_media /app/staticfiles
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import os,urllib.request,sys; req=urllib.request.Request('http://127.0.0.1:%s/health/' % os.environ.get('PORT','8000'), headers={'Host': os.environ['DJANGO_ALLOWED_HOSTS'].split(',')[0].strip()}); sys.exit(0 if urllib.request.urlopen(req).status==200 else 1)"
CMD ["sh", "scripts/docker-entrypoint.sh"]
