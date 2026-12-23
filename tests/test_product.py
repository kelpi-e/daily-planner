from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
from unittest.mock import patch
from django.test import TestCase, Client
from django.db import IntegrityError, transaction, connection
from app import service as s, views
from app.models import User, Task, Note, Event, Daily, TYPES
from app.forms import Registration, TaskForm, EventForm, NoteForm

D=date(2028,2,29)
T=datetime(2028,2,29,23)
PW='abcDEF12'
DATA={
    'task':dict(title='Доклад',due_date=D,status='active'),
    'note':dict(title='План',note_date=D,body='ТЕСТ 10%'),
    'event':dict(title='Сбор',starts_at=T,
                 ends_at=T+timedelta(hours=2),location='ЮФУ')
}

class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a=s.register('a@example.test',PW)
        cls.b=User.objects.create(email='b@example.test',password='!')
        cls.root=User.objects.create(
            email='root@example.test',password='!',role_id=2)

    def setUp(self):
        self.client.force_login(self.a)

    def post(self,url,**data):
        return self.client.post(url,data,secure=True)

    def get(self,url):
        return self.client.get(url,secure=True)

    def add(self,k='task',user=None,**changes):
        return TYPES[k].objects.create(
            user=user or self.a,**(DATA[k]|changes))

    def invalid(self,fn):
        with self.assertRaises(IntegrityError),transaction.atomic():
            fn()

class Forms(Base):
    def test_F1(self):
        """Пароли из 7 и 8 знаков дают отказ и допуск."""
        for n in (7,8):
            f=Registration(dict(email='c@example.test',password='x'*n))
            self.assertEqual(f.is_valid(),n==8)

    def test_F2(self):
        """Плохой адрес и повтор с иным регистром дают ошибку email."""
        for email in ('bad','A@EXAMPLE.TEST'):
            f=Registration(dict(email=email,password=PW))
            self.assertIn('email',f.errors)

    def test_F3(self):
        """Для всех типов принимаются 1 и 200 знаков, отклоняются 0 и 201."""
        for form,k in [(TaskForm,'task'),(NoteForm,'note'),
                       (EventForm,'event')]:
            for n in [0,1,200,201]:
                f=form(DATA[k]|dict(title='  '+'Я'*n+'  '))
                self.assertEqual(f.is_valid(),n in (1,200))

    def test_F4(self):
        """29 февраля 2027 г. и пустая дата недопустимы."""
        for x in ('2027-02-29',''):
            self.assertIn('due_date',TaskForm(
                DATA['task']|dict(due_date=x)).errors)
            self.assertIn('note_date',NoteForm(
                DATA['note']|dict(note_date=x)).errors)

    def test_F5(self):
        """Отрицательный и нулевой интервалы запрещены, секунда допустима."""
        for n in [-1,0,1]:
            f=EventForm(DATA['event']|dict(ends_at=T+timedelta(seconds=n)))
            self.assertEqual(f.is_valid(),n>0)

class Access(Base):
    def test_A1(self):
        """Регистрация открывает сеанс обычного пользователя и хеширует пароль."""
        r=self.post('/register/',email='C@example.test',password=PW,role_id=2)
        u=User.objects.get(email='c@example.test')
        self.assertEqual(r.status_code,302)
        self.assertEqual(u.role_id,1)
        self.assertTrue(u.check_password(PW))
        self.assertNotEqual(u.password,self.a.password)
        self.assertEqual(int(self.client.session['_auth_user_id']),u.pk)

    def test_A2(self):
        """Неверный пароль отклонён, вход и выход меняют доступ."""
        self.post('/logout/')
        for pw,code in [('wrong',200),(PW,302)]:
            r=self.post('/login/',email=self.a.email,password=pw)
            self.assertEqual(r.status_code,code)
            self.assertEqual(self.get('/').status_code,502-code)
        self.post('/logout/')
        for url in ['/','/calendar/','/new/task/','/export/',
                    '/stats/','/help/','/admin/']:
            self.assertEqual(self.get(url).status_code,302)

    def test_A3(self):
        """HTTP перенаправляется на HTTPS, запись без CSRF запрещена."""
        c=Client(enforce_csrf_checks=True)
        self.assertTrue(c.get('/').url.startswith('https://'))
        self.assertEqual(c.post('/login/',secure=True).status_code,403)
        self.assertContains(self.get('/login/'),'type="password"')

    def test_A4(self):
        """Повтор регистрации и короткий пароль не создают аккаунт."""
        for email,pw in [(self.a.email,PW),('new@example.test','short')]:
            r=self.post('/register/',email=email,password=pw)
            self.assertTrue(r.context['form'].errors)
        self.assertEqual(User.objects.count(),3)

class Records(Base):
    def test_R1(self):
        """Для трёх типов создание, чтение, изменение и удаление успешны."""
        for k,m in TYPES.items():
            r=self.post(f'/new/{k}/',user_id=self.b.id,**DATA[k])
            self.assertEqual(r.status_code,302)
            obj=m.objects.get()
            self.assertEqual(obj.user,self.a)
            url=f'/edit/{k}/{obj.pk}/'
            self.assertContains(self.get(url),obj.title)
            self.post(url,**(DATA[k]|dict(title='Правка')))
            self.assertEqual(m.objects.get().title,'Правка')
            self.post(f'/delete/{k}/{obj.pk}/')
            self.assertFalse(m.objects.exists())

    def test_R2(self):
        """Чужие записи закрыты для чтения, правки и удаления обеими ролями."""
        for k,m in TYPES.items():
            obj=self.add(k)
            for u in (self.b,self.root):
                self.client.force_login(u)
                url=f'/edit/{k}/{obj.pk}/'
                for r in (self.get(url),self.post(url,**DATA[k]),
                          self.post(f'/delete/{k}/{obj.pk}/')):
                    self.assertEqual(r.status_code,404)
                self.assertTrue(m.objects.filter(pk=obj.pk).exists())
                self.assertFalse(self.get('/?scope=all').context['rows'])

    def test_R3(self):
        """Некорректный срок, статус или длинное название не сохраняются."""
        for change in (dict(title='x'*201),dict(due_date='bad'),
                       dict(status='bad')):
            r=self.post('/new/task/',**(DATA['task']|change))
            self.assertIn(next(iter(change)),r.context['form'].errors)
        self.assertFalse(Task.objects.exists())

    def test_R4(self):
        """Пересечение допускается с предупреждением, касание без него."""
        self.add('event')
        for n in [2,0]:
            r=self.post('/new/event/',**(DATA['event']|dict(
                starts_at=T+timedelta(hours=n),ends_at=T+timedelta(hours=4))))
            self.assertEqual('пересекается' in self.get(r.url).content.decode(),n==0)
        self.assertEqual(Event.objects.count(),3)

    def test_R5(self):
        """Ошибочный статус и изменение чужой задачи отклоняются."""
        x=self.add(user=self.b)
        url=f'/status/{x.pk}/'
        self.assertEqual(self.post(url,status='bad').status_code,400)
        self.assertEqual(self.post(url,status='done').status_code,404)
        self.assertEqual(Task.objects.get().status,'active')

class Calendar(Base):
    def test_C1(self):
        """Событие через полночь видно в двух месяцах, в третий день отсутствует."""
        self.add('event')
        for i in range(3):
            day=D+timedelta(days=i)
            c=self.get('/calendar/?day='+str(day)).context
            self.assertEqual(day in c['occupied'],i<2)
            self.assertEqual(len(c['rows']),int(i<2))

    def test_C2(self):
        """Полночь окончания исключается, чужие даты не заняты."""
        self.add('event',ends_at=T+timedelta(hours=1))
        self.add('note',self.b,note_date=D+timedelta(days=1))
        self.assertFalse(s.month(self.a,D+timedelta(days=1))['occupied'])

    def test_C3(self):
        """Задача и заметка отмечают срок и выбранную дату."""
        self.add()
        self.add('note',note_date=D-timedelta(days=1))
        self.assertEqual(s.month(self.a,D)['occupied'],{D,D-timedelta(days=1)})

    def test_C4(self):
        """Фильтры всех записей, активных и выполненных задач дают 4, 1, 1."""
        for k in TYPES:
            self.add(k)
        self.add(status='done')
        for state,n in [('',4),('active',1),('done',1)]:
            rows=s.listing(self.a,D,'',state)
            self.assertEqual(len(rows),n)
            if state:
                self.assertEqual(rows[0].status,state)

    def test_C5(self):
        """Поиск без учёта регистра в названии, описании, тексте и месте."""
        self.add(description='Наука')
        self.add('event')
        self.add('note')
        self.add('note',self.b)
        for q,n in [('КЛАД',1),('наук',1),('тест',1),('юфу',1),
                    ('%',1),('_',0),('Нет такого',0)]:
            self.assertEqual(len(s.listing(self.a,D,q,'')),n)

    def test_C6(self):
        """Поиск за все даты находит запись за пределами выбранного дня."""
        self.add()
        self.assertFalse(s.listing(self.a,D.replace(day=1),'док',''))
        self.assertEqual(len(s.listing(self.a,D.replace(day=1),'док','',True)),1)

class Database(Base):
    def test_D1(self):
        """UNIQUE запрещает повтор адреса, внешний ключ запрещает сироту."""
        self.invalid(lambda:User.objects.create(email=self.a.email,password='!'))
        self.invalid(lambda:Task.objects.create(user_id=999,**DATA['task']))

    def test_D2(self):
        """CHECK отклоняет неверный интервал, дату, название и статус."""
        self.invalid(lambda:self.add('event',ends_at=T-timedelta(hours=1)))
        self.invalid(lambda:self.add(status='bad'))
        self.invalid(lambda:self.add(title='   '))
        self.invalid(lambda:s.sql("INSERT INTO notes(user_id,title,note_date) "
            "VALUES(%s,'x','2027-02-29')",self.a.pk))

    def test_D3(self):
        """Удаление владельца на уровне БД каскадно удаляет его записи."""
        for k in TYPES:
            self.add(k,self.b)
        s.sql('DELETE FROM users WHERE id=%s',self.b.pk)
        self.assertFalse(s.sql('SELECT * FROM v_entries'))

    def test_D4(self):
        """Индекс статуса применён, проверка целостности и ссылок успешна."""
        plan=s.sql("EXPLAIN QUERY PLAN SELECT id,title FROM tasks WHERE "
                   "user_id=1 AND status='active' AND due_date BETWEEN "
                   "'2028-01-01' AND '2028-12-31'")
        self.assertIn('ix_tasks_status',str(plan))
        self.assertEqual(s.sql('PRAGMA integrity_check'),[('ok',)])
        self.assertEqual(s.sql('PRAGMA foreign_key_check'),[])
        for name,n in [('foreign_keys',1),('synchronous',2),('secure_delete',1)]:
            self.assertEqual(s.sql('PRAGMA '+name),[(n,)])

    def test_D5(self):
        """Ошибка транзакции отменяет ранее выполненную вставку."""
        self.invalid(lambda:(self.add(),self.add(status='bad')))
        self.assertFalse(Task.objects.exists())

    def test_D6(self):
        """Событие и заметка дают две строки, две сводки одну, удаление одну."""
        self.add('event')
        n=self.add('note',note_date=D+timedelta(days=1))
        def count():
            return len(s.listing(self.a,D+timedelta(days=1),'',''))
        self.assertEqual(count(),2)
        s.daily_report()
        s.daily_report()
        self.assertEqual(Daily.objects.count(),1)
        n.delete()
        self.assertEqual(count(),1)

class Reports(Base):
    def test_P1(self):
        """В JSON UTF-8 по одной собственной записи каждого типа без пароля."""
        for k in TYPES:
            self.add(k)
            self.add(k,self.b,title='Чужое')
        r=self.get('/export/')
        self.assertIn('Доклад',r.content.decode())
        self.assertNotIn('Чужое',r.content.decode())
        self.assertNotIn('password',r.content.decode())
        self.assertEqual([len(x) for x in r.json().values()],[1,1,1])

    def test_P2(self):
        """Пустой набор даёт 0 процентов, период ограничивает пять лучших дат."""
        self.assertEqual(s.analytics(self.a,D,D)['rate'],0)
        for n in range(6):
            self.add(due_date=D-timedelta(days=n))
        self.add(status='done')
        self.add(user=self.b)
        info=s.analytics(self.a,D-timedelta(days=6),D)
        self.assertEqual(len(info['top']),5)
        self.assertEqual(info['top'][0],(str(D),2,1,50.0))
        self.assertEqual(info['rate'],14.29)
        self.assertEqual(len(s.analytics(self.a,D,D)['top']),1)

    def test_P3(self):
        """Сводка обновляет количества на текущую дату без дубликатов."""
        self.add(status='done')
        self.add('event')
        s.daily_report()
        self.add('note')
        x=s.daily_report()
        self.assertEqual((x.users_count,x.tasks_count,x.done_count,
            x.events_count,x.notes_count,Daily.objects.count()),(3,1,1,1,1,1))

    def test_P4(self):
        """Копия SQLite восстанавливает подтверждённую запись после удаления."""
        with TemporaryDirectory() as tmp:
            src=Path(tmp)/'live.db'
            copy=Path(tmp)/'copy.db'
            db=sqlite3.connect(src)
            db.executescript(Path('app/diary.sql').read_text(encoding='utf-8-sig'))
            db.execute("INSERT INTO users VALUES(1,'x@x','!',1,1)")
            db.execute("INSERT INTO tasks(user_id,title,due_date) "
                       "VALUES(1,'План','2028-02-29')")
            db.commit()
            with patch.object(s,'connection') as conn:
                conn.connection=db
                s.backup(copy)
            db.execute('DELETE FROM tasks')
            db.commit()
            restored=sqlite3.connect(copy)
            restored.backup(db)
            self.assertEqual(db.execute('SELECT title FROM tasks').fetchone(),('План',))
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone(),('ok',))
            restored.close()
            db.close()

class Admin(Base):
    def test_M1(self):
        """Пользователь не может открыть панель или запустить сводку."""
        self.assertEqual(self.get('/admin/').status_code,403)
        self.assertEqual(self.post('/admin/',report=1).status_code,403)
        self.assertFalse(Daily.objects.exists())

    def test_M2(self):
        """Блокировка завершает сеанс, разблокировка сохраняет данные."""
        self.add()
        c=Client()
        c.force_login(self.root)
        def flip():
            return c.post('/admin/',dict(account=self.a.pk),secure=True)
        self.assertEqual(flip().status_code,302)
        self.assertEqual(self.get('/').status_code,302)
        self.assertEqual(self.post('/login/',email=self.a.email,
                                   password=PW).status_code,200)
        flip()
        self.assertEqual(self.get('/').status_code,302)
        self.assertEqual(self.post('/login/',email=self.a.email,
                                   password=PW).status_code,302)
        self.assertTrue(Task.objects.filter(user=self.a).exists())

    def test_M3(self):
        """Администратор обновляет сводку и не может блокировать себя."""
        self.client.force_login(self.root)
        self.assertEqual(self.post('/admin/',account=self.root.pk).status_code,404)
        self.post('/admin/',report='1')
        self.assertContains(self.get('/admin/'),'Пользователей 3')

    def test_M4(self):
        """Справка доступна, изменения администратора выводятся как текст."""
        with TemporaryDirectory() as tmp,patch.object(
                views,'helpfile',Path(tmp)/'help.txt'):
            self.assertGreater(len(self.get('/help/').context['info']),1000)
            self.client.force_login(self.root)
            self.post('/admin/',info='Справка '*150+'<b>текст</b>')
            self.assertContains(self.get('/help/'),'&lt;b&gt;')



class PlannerFilters(Base):
    @patch('app.service.today',return_value=D)
    def test_overdue(self,clock):
        late=self.add(due_date=D-timedelta(days=1))
        self.add()
        self.add(status='done',due_date=D-timedelta(days=2))
        self.add(user=self.b,due_date=D-timedelta(days=1))
        url='/?status=overdue&partial=1'
        result=self.get(url)
        self.assertContains(result,'Просрочена на 1 дн.')
        self.assertContains(result,'<article',count=1)
        response=self.post(f'/status/{late.pk}/?calendar=1',status='done',
                           return_query='scope=all&status=overdue')
        self.assertEqual(response.url,'/calendar/?scope=all&status=overdue')
        self.assertNotContains(self.get(url),'<article')
        s.set_status(self.a,late.pk,'active')
        self.assertContains(self.get(url),'<article')

    def test_period(self):
        self.add('event')
        self.add('note')
        self.add()
        self.add(status='done',due_date=D+timedelta(days=1))
        query='?scope=range&start=2028-02-29&end=2028-03-01'
        self.assertContains(self.get('/'+query),'<article',count=4)
        self.assertContains(self.get('/'+query+'&kind=note&q=тест&partial=1'),'<article',count=1)
        self.assertContains(self.get('/'+query+'&kind=event&start=2028-03-01'),'Сбор')
        self.assertContains(self.get('/stats/'+query+'&end=2028-02-29'),'Выполнено 0 из 1 задач')
        self.assertEqual(self.get('/'+query+'&end=2028-02-28').status_code,400)

    def test_metrics(self):
        url='/admin/?metrics=1'
        self.assertEqual(self.get(url).status_code,403)
        self.client.force_login(self.root)
        data=self.get(url).json()
        self.assertEqual(data['users'],3)
        self.assertGreater(self.get(url).json()['requests'],data['requests'])
