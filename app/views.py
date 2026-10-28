from django.contrib import auth,messages
from django.db import IntegrityError,transaction
from django.shortcuts import render,redirect
from django.urls import path
from django.views.decorators.http import require_POST,require_http_methods
from .forms import Login,Registration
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

urlpatterns=[
 path('login/',access),path('register/',access,{'signup':True}),path('logout/',leave),
]
