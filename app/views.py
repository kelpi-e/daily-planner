from datetime import date,datetime,timedelta
from django.conf import settings
from django.contrib import auth,messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError,OperationalError,transaction
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse,Http404,JsonResponse
from django.shortcuts import render,redirect
from django.urls import path,re_path
from django.utils.deprecation import MiddlewareMixin
from django.views.decorators.http import require_POST,require_http_methods
from django.views.static import serve
from .forms import FORMS,Login,Registration
from .models import User,Event,Daily
from . import service as s

from . import monitor

class Errors(MiddlewareMixin):
    def process_request(self,request):
        monitor.record()

    def process_exception(self,request,exception):
        if isinstance(exception,OperationalError) and 'locked' in str(exception):
            return HttpResponse('База временно занята. Повторите операцию.',status=503)

def page(r,screen,**data):
    return render(r,'main.html',dict(screen=screen,**data))

@require_http_methods(['GET','POST'])
def access(r,signup=False):
    form=(Registration if signup else Login)(r.POST if r.method=='POST' else None)
    if form.is_valid():
        if signup:
            try:
                with transaction.atomic():
                    user=s.register(**form.cleaned_data)
            except IntegrityError:
                user=None
                form.add_error('email','Этот адрес уже занят.')
        else:
            user=auth.authenticate(r,**form.cleaned_data)
            if not user:
                form.add_error(None,'Проверьте адрес и пароль. Возможно, учётная запись заблокирована.')
        if user:
            auth.login(r,user)
            return redirect('/')
    return page(r,'auth',form=form,signup=signup)

@require_POST
def leave(r):
    auth.logout(r)
    return redirect('/login/')

def parse(value,default):
    try:
        d=date.fromisoformat(value) if value else default
        if d.year in (1,9999):
            raise ValueError
        return d
    except ValueError:
        raise Http404

@login_required
def home(r,screen='list'):
    today=s.today()
    day=parse(r.GET.get('day'),today)
    state=r.GET.get('status','')
    q=r.GET.get('q','').strip()
    if state not in ('','active','done','overdue'):
        raise Http404
    all_dates=r.GET.get('scope')=='all'
    if state=='overdue' and 'scope' not in r.GET:
        all_dates=True
    period=r.GET.get('scope')=='range'
    kind=r.GET.get('kind','')
    if kind and kind not in FORMS:
        raise Http404
    if kind in ('event','note'):
        state=''
    a=parse(r.GET.get('start'),day) if period else day
    b=parse(r.GET.get('end'),a) if period else day
    if b<a:
        return HttpResponse('Дата окончания раньше начала периода.',status=400)
    rows=s.listing(r.user,a,q,state,all_dates,kind,b)
    if r.GET.get('partial'):
        return render(r,'rows.html',dict(rows=rows,day=day,period=period,all_dates=all_dates,
                    kind=kind,q=q,status=state))
    return page(r,screen,day=day,today=today,q=q,status=state,all_dates=all_dates,
        rows=rows,period=period,a=a,b=b,kind=kind,yesterday=day-timedelta(days=1),tomorrow=day+timedelta(days=1),
        **s.month(r.user,day),**s.analytics(r.user,date.min,date.max))

labels={'task':'Задача','event':'Событие','note':'Заметка'}

@login_required
@transaction.atomic
def edit(r,kind,pk=None):
    if kind not in FORMS:
        raise Http404
    obj=s.owned(r.user,kind,pk) if pk else None
    d=parse(r.GET.get('day'),s.today())
    start=datetime.combine(d,datetime.min.time())+timedelta(hours=10)
    initial={} if obj else dict(note_date=d,due_date=d,starts_at=start,ends_at=start+timedelta(hours=1))
    form=FORMS[kind](r.POST if r.method=='POST' else None,instance=obj,initial=initial)
    if form.is_valid():
        item=form.save(commit=False)
        item.user=r.user
        if kind=='task' and item.status=='active':
            item.completed_at=None
        target={'task':'due_date','event':'starts_at','note':'note_date'}[kind]
        day=getattr(item,target)
        if day.year in (1,9999):
            form.add_error(target,'Допустимы годы со 2 по 9998.')
        else:
            item.save()
            if kind=='event' and s.events(r.user,item.starts_at,item.ends_at).exclude(pk=item.pk).exists():
                messages.warning(r,'Запись сохранена. Время пересекается с другим событием.')
            else:
                messages.success(r,'Запись сохранена')
            return redirect('/?day='+day.isoformat()[:10])
    return page(r,'edit',form=form,kind=kind,label=labels[kind],obj=obj,day=d)

@login_required
@require_POST
def delete(r,kind,pk):
    if kind not in FORMS:
        raise Http404
    s.owned(r.user,kind,pk).delete()
    messages.success(r,'Запись удалена')
    return redirect('/?day='+str(parse(r.POST.get('day'),s.today())))

@login_required
@require_POST
def status(r,pk):
    value=r.POST.get('status')
    if value not in ('active','done'):
        return HttpResponse(status=400)
    day=parse(r.POST.get('day'),s.today())
    s.set_status(r.user,pk,value)
    target='/calendar/' if r.GET.get('calendar') else '/'
    if r.POST.get('return_query'):
        from urllib.parse import urlencode,parse_qsl
        return redirect(target+'?'+urlencode(parse_qsl(r.POST['return_query'])))
    return redirect(target+'?day='+str(day))

@login_required
def download(r):
    res=JsonResponse(s.export(r.user),json_dumps_params={'ensure_ascii':False,'indent':2})
    res['Content-Disposition']='attachment; filename="diary.json"'
    res['Cache-Control']='no-store'
    return res

@login_required
def stats(r):
    b=parse(r.GET.get('end'),s.today())
    a=parse(r.GET.get('start'),b.replace(day=1))
    if b<a:
        return HttpResponse('Дата окончания раньше начала периода.',status=400)
    data=s.analytics(r.user,a,b)
    peak=data['top'][0][1] if data['top'] else 1
    bars=[(date.fromisoformat(d),n,k,round(n*100/peak),round(k*100/n,2))
          for d,n,k,_ in data['top']]
    return page(r,'stats',a=a,b=b,bars=bars,**data)

helpfile=settings.DATA/'help.txt'
def text():
    return (helpfile if helpfile.exists() else settings.BASE/'help.txt').read_text(encoding='utf-8-sig')

@login_required
def help_page(r):
    return page(r,'help',info=text())

@login_required
def admin(r):
    if r.user.role_id!=2:
        raise PermissionDenied
    if r.method=='POST':
        if 'account' in r.POST:
            if not r.POST['account'].isdigit():
                return HttpResponse(status=400)
            s.block(r.user,int(r.POST['account']))
        elif 'report' in r.POST:
            s.daily_report()
        elif len(r.POST.get('info','').strip())>=1000:
            tmp=helpfile.with_suffix('.tmp')
            tmp.write_text(r.POST['info'].strip(),encoding='utf8')
            tmp.replace(helpfile)
        else:
            return HttpResponse('Минимальный объём справки — 1000 символов.',status=400)
        return redirect('/admin/')
    metrics=monitor.snapshot()
    metrics['users']=User.objects.count()
    if r.GET.get('metrics'):
        return JsonResponse(metrics,headers={'Cache-Control':'no-store'})
    return page(r,'admin',metrics=metrics,users=User.objects.filter(role_id=1),info=text(),
                reports=Daily.objects.order_by('-report_date'))

urlpatterns=[
 path('',home),path('calendar/',home,{'screen':'calendar'}),
 path('login/',access),path('register/',access,{'signup':True}),path('logout/',leave),
 path('new/<str:kind>/',edit),path('edit/<str:kind>/<int:pk>/',edit),
 path('delete/<str:kind>/<int:pk>/',delete),path('status/<int:pk>/',status),
 path('export/',download),path('stats/',stats),path('admin/',admin),path('help/',help_page),
 re_path(r'^assets/(?P<path>[a-z]+\.(?:css|js|svg))$',serve,{'document_root':settings.BASE/'assets'})]
