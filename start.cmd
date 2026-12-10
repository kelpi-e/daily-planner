@echo off
setlocal
cd /d "%~dp0"
where docker >nul 2>nul || goto missing
docker info >nul 2>nul
if errorlevel 1 (
  echo Starting Docker Desktop...
  docker desktop start --timeout 120 || goto failed
)
docker compose up -d --build --wait --wait-timeout 120 || goto failed
set "url=https://127.0.0.1:8443/"
set "browser=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not exist "%browser%" set "browser=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if not exist "%browser%" goto fallback
set "pin="
for /f "delims=" %%i in ('docker compose exec -T diary python -c "import hashlib,base64,ssl;from cryptography import x509;from cryptography.hazmat.primitives import serialization as s;c=x509.load_der_x509_certificate(ssl.PEM_cert_to_DER_cert(ssl.get_server_certificate(('127.0.0.1',8443))));print(base64.b64encode(hashlib.sha256(c.public_key().public_bytes(s.Encoding.DER,s.PublicFormat.SubjectPublicKeyInfo)).digest()).decode())"') do set "pin=%%i"
if not defined pin goto fallback
start "" "%browser%" --user-data-dir="%LOCALAPPDATA%\SFEDU-Diary\Browser" --no-first-run --no-default-browser-check --ignore-certificate-errors-spki-list="%pin%" --new-window "%url%"
exit /b 0
:fallback
start "" "%url%"
exit /b 0
:missing
echo Please install Docker Desktop with Linux containers.
goto stop
:failed
echo Docker startup failed. Check Docker Desktop and port 8443.
docker compose logs --tail 20 diary
:stop
pause
exit /b 1
