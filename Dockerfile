# 뺏긴 질문 되찾기 — GenRank 주간 미션 보드 웹 서비스
# Python 표준 라이브러리만 사용하므로 의존성 설치 단계가 없습니다.
# Railway(1순위)/Render(폴백)/Fly.io 공통으로 사용합니다.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    TRUST_PROXY=1 \
    TRUST_PROXY_HOPS=1

WORKDIR /app

# 실행에 필요한 코드만 복사 (docs/tests/video 제외)
COPY app ./app
COPY static ./static

# 비루트 실행 + 어댑터 캐시(.cache) 쓰기 권한
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/.cache \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# 플랫폼이 주입하는 PORT를 그대로 사용해 경량 헬스체크 엔드포인트를 확인
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/healthz', timeout=4)"

CMD ["python", "-m", "app.server"]
