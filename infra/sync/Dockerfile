# Build from the repository root: docker build -f infra/sync/Dockerfile .
# The context is limited by the .dockerignore at the root. Nothing is pushed anywhere.
FROM public.ecr.aws/lambda/python:3.13 AS requirements
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv
WORKDIR /build
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-default-groups --no-emit-project --output-file requirements.txt

FROM public.ecr.aws/lambda/python:3.13
COPY --from=requirements /build/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt
COPY pyproject.toml README.md LICENSE /tmp/oura-lab/
COPY src /tmp/oura-lab/src
RUN pip install --no-cache-dir --no-deps /tmp/oura-lab && rm -rf /tmp/oura-lab
COPY tests/fixtures/api/normal_day.json ${LAMBDA_TASK_ROOT}/fixtures/snapshot.json
CMD ["oura_lab.backend.aws.lambda_sync.lambda_handler"]
