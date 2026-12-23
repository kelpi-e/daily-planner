from datetime import datetime,date,timedelta
from calendar import Calendar
import sqlite3
from django.db import connection,transaction
from django.shortcuts import get_object_or_404
from django.core.exceptions import PermissionDenied
from .models import User,Task,Event,Note,Daily,TYPES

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

def listing(user,day,q,status,all_dates=False,kind_filter="",end=None):
    current=today()
    end=end or day
    ids=None
    if q:
        ids=sql("""SELECT kind,id FROM v_entries WHERE user_id=%s AND
        (instr(fold(title),fold(%s))>0 OR instr(fold(body),fold(%s))>0)""",user.pk,q,q)
    rows=[]
    for kind,model in TYPES.items():
        if (kind_filter and kind!=kind_filter) or (status and kind!='task'):
            continue
        qs=model.objects.filter(user=user)
        if status=='overdue':
            qs=qs.filter(status='active',due_date__lt=current)
        elif status:
            qs=qs.filter(status=status)
        if not all_dates:
            if kind=='event':
                qs=events(user,day,end+timedelta(days=1))
            else:
                qs=qs.filter(**{('due_date' if kind=='task' else 'note_date')+'__range':(day,end)})
        if ids is not None:
            qs=qs.filter(pk__in=[i for k,i in ids if k==kind])
        for obj in qs:
            obj.kind=kind
            obj.overdue=kind=='task' and obj.status=='active' and obj.due_date<current
            if obj.overdue:
                obj.late_days=(current-obj.due_date).days
            obj.day=getattr(obj,'due_date',None) or getattr(obj,'note_date',None) or obj.starts_at.date()
            rows.append(obj)
    return sorted(rows,key=lambda x:(x.day,x.kind,getattr(x,'starts_at',datetime.min),x.pk))

def month(user,day):
    start=day.replace(day=1)
    end=(start+timedelta(days=32)).replace(day=1)
    occupied=set()
    for model,key in [(Task,'due_date'),(Note,'note_date')]:
        occupied.update(model.objects.filter(user=user,**{key+'__gte':start,key+'__lt':end}).values_list(key,flat=True))
    for e in events(user,start,end):
        d=max(start,e.starts_at.date())
        while d<end and datetime.combine(d,datetime.min.time())<e.ends_at:
            occupied.add(d)
            d+=timedelta(days=1)
    return dict(days=list(Calendar().itermonthdates(day.year,day.month)),occupied=occupied,
                prev=start-timedelta(days=1),following=end)

def analytics(user,a,b):
    total,done=sql("""SELECT count(*),coalesce(sum(status='done'),0)
        FROM tasks WHERE user_id=%s AND due_date BETWEEN %s AND %s""",user.id,a,b)[0]
    top=sql("""SELECT due_date,count(*),sum(status='done'),round(100.0*sum(status='done')/count(*),2)
    FROM tasks WHERE user_id=%s AND due_date BETWEEN %s AND %s GROUP BY due_date
    ORDER BY count(*) DESC,due_date LIMIT 5""",user.id,a,b)
    return dict(total=total,done=done,remaining=total-done,rate=round(100*done/total,2) if total else 0,top=top)

@transaction.atomic
def export(user):
    return {m._meta.db_table:list(m.objects.filter(user=user).order_by('id').values()) for m in TYPES.values()}

@transaction.atomic
def daily_report():
    return Daily.objects.update_or_create(report_date=today(),defaults=dict(
        users_count=User.objects.filter(is_active=True).count(),tasks_count=Task.objects.count(),
        done_count=Task.objects.filter(status='done').count(),events_count=Event.objects.count(),
        notes_count=Note.objects.count()))[0]

@transaction.atomic
def block(actor,pk):
    if actor.role_id!=2:
        raise PermissionDenied
    u=get_object_or_404(User,pk=pk,role_id=1)
    u.is_active=not u.is_active
    u.save(update_fields=['is_active'])
    if not u.is_active:
        from django.contrib.sessions.models import Session
        for session in Session.objects.iterator():
            if session.get_decoded().get('_auth_user_id')==str(pk):
                session.delete()

def backup(path):
    connection.ensure_connection()
    with sqlite3.connect(path) as dest:
        connection.connection.backup(dest)
    dest.close()
