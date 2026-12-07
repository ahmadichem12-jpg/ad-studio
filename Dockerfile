FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-inter curl && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir yt-dlp
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV STUDIO_HOME=/data
VOLUME ["/data"]
EXPOSE 8766
CMD ["python", "-m", "studio.cli", "serve", "--port", "8766"]
