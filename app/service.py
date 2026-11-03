from datetime import datetime,date,timedelta
from django.db import connection,transaction
from django.shortcuts import get_object_or_404
from .models import User,Task,Event,Note,TYPES

def today():
    from datetime import UTC
    return datetime.now(UTC).date()

def register(email,password):
    u=User(email=email.lower())
    u.set_password(password)
    u.save()
    return u

def owned(user,kind,pk):
    return get_object_or_404(TYPES[kind],user=user,pk=pk)

@transaction.atomic
def set_status(user,pk,status):
    t=owned(user,'task',pk)
    t.status=status
    if status=='active':
        t.completed_at=None
    t.save(update_fields=['status','completed_at'])

def sql(query,*args):
    with connection.cursor() as c:
        c.execute(query,args)
        return c.fetchall()

def events(user,start,end):
    return Event.objects.filter(user=user,starts_at__lt=end,ends_at__gt=start)

def listing(user,day,q,status,all_dates=False):
    ids=None
    if q:
        ids=sql("""SELECT kind,id FROM v_entries WHERE user_id=%s AND
        (instr(fold(title),fold(%s))>0 OR instr(fold(body),fold(%s))>0)""",user.pk,q,q)
    rows=[]
    for kind,model in TYPES.items():
        if status and kind!='task':
            continue
        qs=model.objects.filter(user=user)
        if status:
            qs=qs.filter(status=status)
        if not all_dates:
            if kind=='event':
                qs=events(user,day,day+timedelta(days=1))
            else:
                qs=qs.filter(**{('due_date' if kind=='task' else 'note_date'):day})
        if ids is not None:
            qs=qs.filter(pk__in=[i for k,i in ids if k==kind])
        for obj in qs:
            obj.kind=kind
            obj.day=getattr(obj,'due_date',None) or getattr(obj,'note_date',None) or obj.starts_at.date()
            rows.append(obj)
    return sorted(rows,key=lambda x:(x.day,x.kind,getattr(x,'starts_at',datetime.min),x.pk))
