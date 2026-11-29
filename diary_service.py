import os,sys,getpass
os.environ.setdefault('DJANGO_SETTINGS_MODULE','app.settings')
import django
django.setup()
from app.service import daily_report,backup,register
from app.forms import Registration
from django.core.management import call_command
if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd=='init':
        call_command('migrate',interactive=False)
    elif cmd=='report':
        print(daily_report().report_date)
    elif cmd=='backup':
        backup(sys.argv[2])
    elif cmd=='admin':
        form=Registration(dict(email=input('Email: '),password=getpass.getpass()))
        if not form.is_valid():
            sys.exit(form.errors.as_text())
        u=register(**form.cleaned_data)
        u.role_id=2
        u.save()
    else:
        sys.exit('init | admin | report | backup FILE')
