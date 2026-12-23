# 本地 {database} 测试

## 概述

本节介绍如何使用 Docker 搭建本地 {database} 测试环境。

## 用 Docker 运行 {database}

```bash
# Run {database} container
docker run -d \
  --name {backend}-test \
  -e {DB_ENV_USER}=test \
  -e {DB_ENV_PASSWORD}=test \
  -e {DB_ENV_DB}=test \
  -p {port}:{port} \
  {docker-image}:{version}
```

## 使用 Docker Compose

```yaml
# docker-compose.yml
version: '3.8'

services:
  {backend}:
    image: {docker-image}:{version}
    environment:
      {DB_ENV_USER}: test
      {DB_ENV_PASSWORD}: test
      {DB_ENV_DB}: test
    ports:
      - "{port}:{port}"
    volumes:
      - {backend}_data:{data-path}

volumes:
  {backend}_data:
```

```bash
docker-compose up -d
```

## 运行测试

```bash
# Set environment variables
export DB_HOST=localhost
export DB_PORT={port}
export DB_DATABASE=test
export DB_USER=test
export DB_PASSWORD=test

# Run tests (serially)
pytest tests/
```

> **注意**：测试必须串行执行。测试套件使用固定的表名，并行执行会导致冲突和失败。

```bash
# DO NOT use parallel execution
pytest -n auto          # ❌ WILL CAUSE FAILURES
pytest -n 4             # ❌ WILL CAUSE FAILURES

# Always run tests serially (default behavior)
pytest                  # ✅ Correct
```

💡 *AI Prompt:* "Docker 与 Docker Compose 有什么区别？"
