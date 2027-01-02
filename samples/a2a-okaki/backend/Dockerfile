# 2段に分け、動く段には venv とアプリのコードだけを持っていく
FROM python:3.14.9-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv
# ベースイメージの Python を使う（uv が別に落とすと、動く段に無い Python を venv が指してしまう）。
# バイトコードを先に作り、起動を速くする
ENV UV_PYTHON_DOWNLOADS=never \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .

FROM python:3.14.9-slim
WORKDIR /app
COPY --from=build /app /app
RUN useradd --system --no-create-home app
USER app
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
# Cloud Run では frontend のコンテナだけが外からの通信を受ける。こちらは同じ場所の中からだけ届く
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8081", "--no-access-log"]
