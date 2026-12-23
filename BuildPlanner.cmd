@echo off
setlocal
cd /d "%~dp0"
if not exist "app\settings.py" goto missing
if not exist "server.py" goto missing
set "B=%TEMP%\PlannerBuild-%RANDOM%-%RANDOM%"
mkdir "%B%" || goto fail
py -3.13 -m venv "%B%\env" || python -m venv "%B%\env" || goto fail
set "P=%B%\env\Scripts\python.exe"
"%P%" -m pip install Django==5.2.20 cryptography==50.0.2 pyinstaller tzdata || goto fail
"%P%" -c "import pathlib,sys; pathlib.Path(sys.argv[2]).write_bytes(pathlib.Path(sys.argv[1]).read_bytes().split(b'::LAUNCHER'+b'::')[-1].lstrip())" "%~f0" "%B%\desktop.py" || goto fail
"%P%" -m PyInstaller --clean --onefile --console --name Planner --paths "%CD%" --specpath "%B%" --workpath "%B%\work" --distpath "%B%\out" --collect-all app --collect-all django --collect-all tzdata --add-data "%CD%\assets:assets" --add-data "%CD%\app\templates:app/templates" --add-data "%CD%\app\diary.sql:app" --add-data "%CD%\help.txt:." "%B%\desktop.py" || goto fail
"%B%\out\Planner.exe" --self-test || goto fail
if exist Planner.exe goto exists
copy /-Y "%B%\out\Planner.exe" "Planner.exe" || goto fail
echo Ready. Double-click Planner.exe to start. Close its console to stop.
pause
exit /b 0
:exists
echo Existing Planner.exe preserved. New build in "%B%\out"
start "" explorer.exe "%B%\out"
pause
exit /b 0
:missing
echo Place BuildPlanner.cmd in the planner folder next to server.py.
pause
exit /b 1
:fail
echo Build failed. See the error above. Check Python 3.13 and Internet access.
pause
exit /b 1
::LAUNCHER::
import os, sys, tempfile, ssl, threading, webbrowser, traceback
from pathlib import Path

def main():
    test = '--self-test' in sys.argv
    folder = Path(sys.executable).resolve().parent
    if test:
        tmp = tempfile.TemporaryDirectory()
        data = Path(tmp.name)
    elif (folder/'data'/'diary.sqlite3').exists():
        data = folder/'data'
    else:
        data = Path(os.environ['LOCALAPPDATA'])/'Planner'/'data'
    os.environ['DIARY_DATA'] = str(data)
    os.environ['DJANGO_SETTINGS_MODULE'] = 'app.settings'
    import server
    from django.core.management import call_command
    from django.test import Client
    from app.models import User
    from django.conf import settings
    from wsgiref.simple_server import make_server
    with make_server('127.0.0.1',0 if test else 8443,server.application,server.Server,server.Handler) as httpd:
        call_command('migrate',interactive=False,verbosity=0)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(server.certificate())
        httpd.socket = tls.wrap_socket(httpd.socket, server_side=True)
        if test:
            client = Client()
            from app.service import register
            user = register('check@example.test',os.urandom(24).hex())
            user.role_id = 2
            user.save()
            client.force_login(user)
            for url in ['/','/stats/','/admin/','/help/','/assets/app.js','/assets/style.css']:
                response = client.get(url,secure=True)
                if response.status_code != 200:
                    raise RuntimeError(url)
                response.close()
            from django.db import connections
            connections.close_all()
            tmp.cleanup()
            print('Self-test OK')
            return
        url = 'https://127.0.0.1:8443/'
        print('Planner',url,'\nData:',data,'\nClose this window to stop.')
        threading.Timer(0.5,webbrowser.open,args=(url,)).start()
        httpd.serve_forever()

if __name__ == '__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception:
        traceback.print_exc()
        if '--self-test' not in sys.argv:
            input('Check that port 8443 is free. Press Enter to exit.')
        sys.exit(1)
