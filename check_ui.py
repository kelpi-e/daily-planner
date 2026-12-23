import os,sys,subprocess,tempfile,time,socket,json,platform
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime
out=Path('results')
out.mkdir(exist_ok=True)
base='https://127.0.0.1:18443'
def check(browser,name):
    f=(out/(name+'.txt')).open('w',encoding='utf8')
    def ok(t):
        print(t,flush=True)
        print(t,file=f,flush=True)
    ok(name+' '+browser.version+' '+platform.system()+' '+platform.release())
    ok(datetime.now().isoformat(timespec='seconds'))
    p=browser.new_page(ignore_https_errors=True,viewport={'width':360,'height':800})
    p.set_default_timeout(6000)
    def snap(key):
        p.screenshot(path=str(out/(name+key+'.png')))
    def width(w):
        p.set_viewport_size(dict(width=w,height=880))
    def fit():
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth'),p.url
    def click(css):
        p.locator(css).first.click()
    def fill(k,v):
        p.fill('#id_'+k,v)
    def submit():
        click('form .primary')
        p.wait_for_load_state()
    def new(k,title):
        click('#add')
        click('a[href^="/new/'+k+'"]')
        fit()
        fill('title',title)
    p.goto(base+'/register/')
    fit()
    email=name.lower()+'@example.test'
    fill('email',email)
    fill('password','1234567')
    assert not p.eval_on_selector('form','e=>e.checkValidity()')
    fill('password','Example-1234')
    p.press('#id_password','Enter')
    p.wait_for_selector('#add')
    fit()
    ok('B01 OK registration / keyboard / session')
    new('task','Подготовить доклад')
    fill('description','Сверить список источников')
    submit()
    p.wait_for_selector('article')
    p.once('dialog',lambda dialog: dialog.accept())
    click('.toggle')
    p.wait_for_selector('.toggle.done')
    p.once('dialog',lambda dialog: dialog.accept())
    click('.toggle')
    p.wait_for_selector('.toggle.active')
    ok('B02 OK task and both transitions')
    new('event','Встреча проектной группы')
    day=p.input_value('#id_starts_at')[:10]
    fill('ends_at',day+'T09:00')
    assert not p.eval_on_selector('form:has(#id_ends_at)','e=>e.checkValidity()')
    fill('ends_at',day+'T11:30')
    fill('location','Библиотека')
    submit()
    new('note','Идеи для презентации')
    fill('body','Начать с примера из практики')
    submit()
    p.wait_for_selector('article:nth-of-type(3)')
    ok('B03 OK interval validation / event / note')
    p.goto(base)
    snap('mobile')
    for w in [360,375,390,414,600,768,790,791,900,1010,1011,1140,1280,1440,1920]:
        width(w)
        fit()
    width(1440)
    snap('desktop')
    click('nav a:nth-child(2)')
    p.wait_for_selector('.busy')
    for w in (360,768,791,1024,1366,1920):
        width(w)
        fit()
    width(360)
    snap('calendar')
    click('.busy')
    p.fill('[name=q]','иСТОч')
    p.wait_for_function("document.querySelectorAll('article').length===1")
    p.wait_for_url('**/*q=*')
    assert p.locator('article').count()==1
    ok('B04 OK widths / busy day / Cyrillic search')
    for url in ['/stats/','/help/']:
        p.goto(base+url)
        fit()
    with p.expect_download() as dl:
        click('a[href="/export/"]')
    assert len(json.loads(dl.value.path().read_bytes())['tasks'])==1
    p.goto(base)
    click('a[href^="/edit/note/"]')
    fill('title','План выступления')
    submit()
    click('a[href^="/edit/note/"]')
    p.once('dialog',lambda d:d.accept())
    click('.remove button')
    p.wait_for_selector('.notice')
    assert p.locator('article').count()==2
    click('.user button')
    p.wait_for_selector('#id_email')
    fill('email',email)
    fill('password','Example-1234')
    submit()
    p.wait_for_selector('#add')
    ok('B05 OK help / stats / export / edit / delete / logout / login')
    from app.models import Task,User
    from app.service import today
    from concurrent.futures import ThreadPoolExecutor
    def seed():
        from django.db import connection
        uid=User.objects.get(email=email).pk
        Task.objects.bulk_create([Task(user_id=uid,title='Запись '+str(i),due_date=today()) for i in range(498)])
        connection.close()
    with ThreadPoolExecutor(1) as pool:
        pool.submit(seed).result()
    for w in (360,1440):
        width(w)
        times=[]
        for _ in range(3):
            p.goto(base)
            p.wait_for_function('document.querySelectorAll("article").length===500')
            ms=p.evaluate('''()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(
            ()=>{document.querySelector('article:last-of-type').getBoundingClientRect();resolve(Math.ceil(performance.now()))})))''')
            times.append(ms)
            fit()
        ok('B06 '+str(w)+' 500 rows ms '+str(times))
        assert max(times)<=2000
    ok('OK')
    f.close()
    browser.close()

if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        os.environ['DIARY_DATA']=temp
        os.environ['DJANGO_SETTINGS_MODULE']='app.settings'
        server=subprocess.Popen([sys.executable,'server.py','18443'])
        try:
            for _ in range(100):
                try:
                    socket.create_connection(('127.0.0.1',18443),timeout=.2).close()
                    break
                except OSError:
                    time.sleep(.15)
            import django
            django.setup()
            with sync_playwright() as pw:
                for n in sys.argv[1:] or ['Chrome','Edge','Firefox']:
                    if n=='Firefox':
                        ff=list((Path.home()/'AppData/Local/ms-playwright').glob('firefox-*/firefox/firefox.exe'))
                        browser=pw.firefox.launch(executable_path=str(ff[-1]) if ff and not Path(pw.firefox.executable_path).exists() else None)
                    else:
                        browser=pw.chromium.launch(channel='chrome' if n=='Chrome' else 'msedge')
                    check(browser,n)
        finally:
            server.terminate()
            server.wait()

