# Whole SpecForge pipeline in one image. Only Docker is needed on the host.
#   docker build -t specforge .
#   docker run --rm -v "$PWD/out:/out" specforge run --out /out/tasks --evidence /out/evidence
# The pipeline clones pallets/click@8.5.1 itself; no API key is needed to generate
# and validate tasks (generation is deterministic, $0 model spend).
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /specforge
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY specforge ./specforge
COPY scripts ./scripts

RUN git config --global user.email specforge@local && git config --global user.name specforge \
    && git clone -q https://github.com/pallets/click.git /specforge/work/click \
    && git -C /specforge/work/click checkout -q --detach cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
    && pip install --no-cache-dir -e /specforge/work/click

ENTRYPOINT ["python", "-m", "specforge"]
CMD ["run", "--repo", "/specforge/work/click", "--out", "/out/tasks", "--evidence", "/out/evidence", "--work", "/specforge/work"]
