"""Settings, all from the environment."""
import os

# Where scta-api runs. The only data source of this app.
API_ORIGIN = os.environ.get("SCTA_API_ORIGIN", "http://localhost:8010").rstrip("/")

# Origin used for every link this app writes (resource pages, the RDF alternates). If unset, it comes
# from the request, honouring the X-Forwarded-Proto/Host headers scta-api (and Traefik) send.
PUBLIC_ORIGIN = (os.environ.get("SCTA_PUBLIC_ORIGIN") or "").rstrip("/") or None

# Seconds to wait for scta-api.
API_TIMEOUT = float(os.environ.get("SCTA_API_TIMEOUT", "30"))

# Page size of the "works by this author" list on a person page (the /incoming endpoint).
WORKS_PAGE_SIZE = int(os.environ.get("SCTA_WORKS_PAGE_SIZE", "50"))
