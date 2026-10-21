from django.db import models as m
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db.backends.signals import connection_created
from django.dispatch import receiver

@receiver(connection_created)
def setup(sender, connection, **kwargs):
    connection.connection.create_function('fold',1,str.casefold,deterministic=True)

class Role(m.Model):
    code = m.CharField(unique=True,max_length=5)
    class Meta:
        db_table='roles'

class User(AbstractBaseUser):
    last_login = None
    email = m.EmailField(unique=True)
    role = m.ForeignKey(Role,m.PROTECT,default=1)
    is_active = m.BooleanField(default=True)
    objects = BaseUserManager()
    USERNAME_FIELD = 'email'
    class Meta:
        db_table='users'

class Entry(m.Model):
    user = m.ForeignKey(User,m.CASCADE)
    title = m.CharField('Название',max_length=200)
    class Meta:
        abstract=True

class Task(Entry):
    description = m.TextField('Описание',blank=True)
    due_date = m.DateField('Срок')
    status = m.CharField('Статус',max_length=6,choices=[('active','Активна'),('done','Выполнена')],default='active')
    completed_at = m.DateTimeField(null=True,editable=False)
    class Meta:
        db_table='tasks'

class Event(Entry):
    starts_at = m.DateTimeField('Начало (UTC)')
    ends_at = m.DateTimeField('Окончание (UTC)')
    location = m.TextField('Место',blank=True)
    class Meta:
        db_table='events'

class Note(Entry):
    body = m.TextField('Текст',blank=True)
    note_date = m.DateField('Дата')
    class Meta:
        db_table='notes'

class Daily(m.Model):
    report_date = m.DateField(primary_key=True)
    users_count = m.IntegerField()
    tasks_count = m.IntegerField()
    done_count = m.IntegerField()
    events_count = m.IntegerField()
    notes_count = m.IntegerField()
    class Meta:
        db_table='daily_stats'

TYPES={'task':Task,'event':Event,'note':Note}
