FROM node:20-bookworm-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-pip python3-venv \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY package*.json ./
RUN npm ci --omit=dev

COPY requirements.txt ./
RUN python3 -m venv /opt/pokerkit-venv \
    && /opt/pokerkit-venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/pokerkit-venv/bin/pip install --no-cache-dir -r requirements.txt

ENV PATH="/opt/pokerkit-venv/bin:${PATH}"

COPY . .

EXPOSE 10000
CMD ["npm", "start"]
