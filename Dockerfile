FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends fontconfig fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
ENV CAPTION_FONT="DejaVu Sans"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Mount your videos at /data, e.g. docker run -v "$PWD:/data" clip-repurposer run /data/episode.mp4 -t /data/episode.srt -o /data/clips
ENTRYPOINT ["python", "-m", "clip_repurposer"]
CMD ["demo", "--out", "/data/demo"]
