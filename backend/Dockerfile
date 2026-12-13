FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    git curl ca-certificates nodejs npm \
    && rm -rf /var/lib/apt/lists/* \
    && npm install -g promptfoo

# Install gitleaks and osv-scanner binaries for linux/amd64
RUN curl -sSL https://github.com/gitleaks/gitleaks/releases/download/v8.21.2/gitleaks_8.21.2_linux_x64.tar.gz \
    | tar -xz -C /usr/local/bin gitleaks \
    && curl -sSL https://github.com/google/osv-scanner/releases/download/v1.9.1/osv-scanner_linux_amd64 \
    -o /usr/local/bin/osv-scanner && chmod +x /usr/local/bin/osv-scanner

# Isolate semgrep and garak CLIs so their pins cannot conflict with app deps
RUN python -m venv /opt/tools \
    && /opt/tools/bin/pip install --no-cache-dir semgrep==1.102.0 garak==0.10.2 \
    && ln -s /opt/tools/bin/semgrep /usr/local/bin/semgrep \
    && ln -s /opt/tools/bin/garak /usr/local/bin/garak

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000
