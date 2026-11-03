from datetime import date,timedelta
from django.contrib import auth,messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import Http404
from django.db import IntegrityError,transaction
from django.http import HttpResponse
from django.shortcuts import render,redirect
from django.urls import path
from django.views.decorators.http import require_POST,require_http_methods
from .forms import Login,Registration,TaskForm
from . import service as s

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
def home(r):
    today=s.today()
    day=parse(r.GET.get('day'),today)
    rows=s.listing(r.user,day,'','',False)
    return page(r,'list',day=day,today=today,rows=rows,
        yesterday=day-timedelta(days=1),tomorrow=day+timedelta(days=1))

@login_required
@transaction.atomic
def edit(r,pk=None):
    obj=s.owned(r.user,'task',pk) if pk else None
    d=parse(r.GET.get('day'),s.today())
    initial={} if obj else dict(due_date=d)
    form=TaskForm(r.POST if r.method=='POST' else None,instance=obj,initial=initial)
    if form.is_valid():
        item=form.save(commit=False)
        item.user=r.user
        if item.status=='active':
            item.completed_at=None
        if item.due_date.year in (1,9999):
            form.add_error('due_date','Допустимы годы со 2 по 9998.')
        else:
            item.save()
            messages.success(r,'Запись сохранена')
            return redirect('/?day='+item.due_date.isoformat()[:10])
    return page(r,'edit',form=form,kind='task',label='Задача',obj=obj,day=d)

@login_required
@require_POST
def delete(r,pk):
    s.owned(r.user,'task',pk).delete()
    messages.success(r,'Запись удалена')
    return redirect('/?day='+str(parse(r.POST.get('day'),s.today())))

@login_required
@require_POST
def status(r,pk):
    value=r.POST.get('status')
    if value not in ('active','done'):
        return HttpResponse(status=400)
    s.set_status(r.user,pk,value)
    return redirect('/?day='+str(parse(r.POST.get('day'),s.today())))

urlpatterns=[
 path('',home),
 path('login/',access),path('register/',access,{'signup':True}),path('logout/',leave),
 path('new/task/',edit),path('edit/task/<int:pk>/',edit),
 path('delete/task/<int:pk>/',delete),path('status/<int:pk>/',status),
]
