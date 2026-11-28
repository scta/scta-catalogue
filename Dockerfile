# scta-catalogue: HTML pages for SCTA resources, built at request time from scta-api's resource API.
# No data in the image. scta-theme has no git remote yet, so scripts/build-image.sh first builds it into a
# wheel in vendor/ (gitignored), and this file installs it from there. Build with that script, not by hand.
# The cluster is x86_64; the script builds for linux/amd64.
FROM python:3.13-slim

RUN useradd --create-home --uid 1000 scta

WORKDIR /app

# scta-theme, then the other dependencies, in their own layers so a code change doesn't reinstall them.
COPY vendor/ ./vendor/
RUN pip install --no-cache-dir vendor/*.whl && rm -rf vendor
COPY pyproject.toml ./
RUN python -c "import tomllib; print('\n'.join(d for d in tomllib.load(open('pyproject.toml','rb'))['project']['dependencies'] if d != 'scta-theme'))" \
      > /tmp/requirements.txt \
 && pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt

COPY src ./src
RUN pip install --no-cache-dir --no-deps . && rm -rf src build

ENV PYTHONUNBUFFERED=1
USER scta
EXPOSE 8000

# Links are built from SCTA_PUBLIC_ORIGIN or the X-Forwarded-Proto/Host headers (scta-api and Traefik send them).
CMD ["uvicorn", "scta_catalogue.app:app", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
