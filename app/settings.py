import os, secrets
from pathlib import Path
BASE = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get('DIARY_DATA', BASE/'data')).resolve()
DATA.mkdir(exist_ok=True, parents=True)
key = DATA/'secret'
if not key.exists():
    key.write_text(secrets.token_urlsafe(64))
SECRET_KEY = key.read_text()
ALLOWED_HOSTS = ['localhost','127.0.0.1','testserver']
INSTALLED_APPS = ['django.contrib.contenttypes','django.contrib.auth',
                  'django.contrib.sessions','django.contrib.messages','app']
AUTH_USER_MODEL = 'app.User'
AUTH_PASSWORD_VALIDATORS = [{'NAME':'django.contrib.auth.password_validation.MinimumLengthValidator'}]
ROOT_URLCONF = 'app.views'
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware',
 'django.contrib.sessions.middleware.SessionMiddleware','django.middleware.csrf.CsrfViewMiddleware',
 'django.contrib.auth.middleware.AuthenticationMiddleware','django.contrib.messages.middleware.MessageMiddleware',
 'django.middleware.clickjacking.XFrameOptionsMiddleware','app.views.Errors']
TEMPLATES = [dict(BACKEND='django.template.backends.django.DjangoTemplates', APP_DIRS=True,
 OPTIONS={'context_processors':['django.template.context_processors.request',
 'django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages']})]
DATABASES = {'default':dict(ENGINE='django.db.backends.sqlite3',NAME=DATA/'diary.sqlite3',
 OPTIONS={'transaction_mode':'IMMEDIATE','init_command':'PRAGMA synchronous=FULL; PRAGMA secure_delete=ON; PRAGMA foreign_keys=ON'})}
DEFAULT_AUTO_FIELD = 'django.db.models.AutoField'
USE_TZ = False
TIME_ZONE = 'UTC'
LANGUAGE_CODE = 'ru'
LOGIN_URL = '/login/'
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SECURE_SSL_REDIRECT = True
