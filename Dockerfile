FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DIARY_BIND=0.0.0.0 DIARY_DATA=/data
WORKDIR /srv/diary
COPY requirements.txt .
RUN --mount=type=bind,source=.,target=/context grep -v '^playwright' requirements.txt > runtime.txt && if [ -d /context/wheels ]; then pip install --no-cache-dir --no-index --find-links=/context/wheels -r runtime.txt; else pip install --no-cache-dir -r runtime.txt; fi
RUN useradd --uid 10001 --create-home diary && mkdir /data && chown diary:diary /data
COPY app/ app/
COPY assets/ assets/
COPY server.py manage.py diary_service.py help.txt ./
USER diary
EXPOSE 8443
CMD ["python","server.py"]

