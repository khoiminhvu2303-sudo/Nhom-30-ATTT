# Proposed target environment; not built in this session.
FROM python:3.12-slim
WORKDIR /lab
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt && useradd --create-home --uid 10001 labuser
COPY pyproject.toml ./
COPY tv1 ./tv1
COPY contracts ./contracts
COPY fixtures ./fixtures
COPY tests ./tests
USER labuser
CMD ["python", "-m", "pytest", "-p", "no:cacheprovider", "-q"]
