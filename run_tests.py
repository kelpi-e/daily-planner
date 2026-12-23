from pathlib import Path
import os,sys,datetime,platform,sqlite3,subprocess
import django
out=Path('results')
out.mkdir(exist_ok=True)
groups={'product':'Forms Access Records Calendar Database Reports Admin PlannerFilters',
        'sql':'Insert Update Stats Recovery'}
failed=[]
for module,names in groups.items():
    for name in names.split():
        with (out/(name+'.txt')).open('w',encoding='utf8') as f:
            print(datetime.datetime.now().isoformat(timespec='seconds'),
                  platform.system(),platform.release(),file=f)
            print('Python',platform.python_version(),'SQLite',sqlite3.sqlite_version,
                  'Django',django.get_version(),file=f,flush=True)
            test='tests.test_'+module+'.'+name
            result=subprocess.run([sys.executable,'manage.py','test',test,'-v','2'],
                stdout=f,stderr=f,env=dict(os.environ,PYTHONIOENCODING='utf8'))
            if result.returncode:
                failed.append(name)
            print(name,result.returncode,flush=True)
if failed:
    sys.exit(str(failed))
