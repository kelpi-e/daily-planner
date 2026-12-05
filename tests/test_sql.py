from datetime import datetime, UTC
import sqlite3, subprocess, sys
from pathlib import Path
from tempfile import TemporaryDirectory
from django.db import connection
from django.test import TestCase
from .test_product import Base,D
from app import service as s
from app.models import Task

OLD=datetime(2025,1,1,10)

class Stamp(Base):
    def check_time(self,t,start):
        t.refresh_from_db()
        self.assertIsNotNone(t.completed_at)
        self.assertTrue(start<=t.completed_at<=self.now())

    def now(self):
        return datetime.now(UTC).replace(tzinfo=None,microsecond=0)

class Insert(Stamp):
    def test_I1(self):
        """При вставке активной задачи отметка времени отсутствует."""
        t=self.add()
        t.refresh_from_db()
        self.assertIsNone(t.completed_at)

    def test_I2(self):
        """Только добавленная выполненная задача получает текущее время."""
        a=self.add()
        start=self.now()
        self.check_time(self.add(status='done'),start)
        a.refresh_from_db()
        self.assertIsNone(a.completed_at)

    def test_I3(self):
        """Предварительно заданное время сохраняется при вставке."""
        t=self.add(status='done',completed_at=OLD)
        t.refresh_from_db()
        self.assertEqual(t.completed_at,OLD)

class Update(Stamp):
    def test_U1(self):
        """При завершении первой задачи время второй не меняется."""
        a,b=self.add(),self.add()
        start=self.now()
        s.set_status(self.a,a.pk,'done')
        self.check_time(a,start)
        b.refresh_from_db()
        self.assertIsNone(b.completed_at)

    def test_U2(self):
        """Повторное завершение сохраняет прежнюю отметку."""
        a=self.add(status='done',completed_at=OLD)
        s.set_status(self.a,a.pk,'done')
        a.refresh_from_db()
        self.assertEqual(a.completed_at,OLD)

    def test_U3(self):
        """Повторное назначение active оставляет пустую отметку."""
        a=self.add()
        s.set_status(self.a,a.pk,'active')
        a.refresh_from_db()
        self.assertIsNone(a.completed_at)

    def test_U4(self):
        """Возврат в работу через веб-форму очищает время."""
        a=self.add(status='done',completed_at=OLD)
        self.post(f'/status/{a.pk}/',status='active')
        a.refresh_from_db()
        self.assertEqual((a.status,a.completed_at),('active',None))

class Stats(Base):
    def check(self,n,k,other=(0,0)):
        rows=s.sql('SELECT total,done FROM v_task_stats '
                   'WHERE user_id IN (%s,%s) ORDER BY user_id',
                   self.a.id,self.b.id)
        self.assertEqual(rows,[(n,k),other])

    def test_S1(self):
        """Оба владельца без задач получают по паре (0, 0)."""
        self.check(0,0)

    def test_S2(self):
        """Активная задача даёт первому владельцу (1, 0)."""
        self.add()
        self.check(1,0)

    def test_S3(self):
        """Выполненная задача даёт первому владельцу (1, 1)."""
        self.add(status='done')
        self.check(1,1)

    def test_S4(self):
        """Смешанные статусы у двух владельцев дают (2, 1) и (1, 1)."""
        self.add()
        self.add(status='done')
        self.add(user=self.b,status='done')
        self.check(2,1,(1,1))

    def test_S5(self):
        """После завершения и удаления итоги меняются с (1, 1) на (0, 0)."""
        t=self.add()
        s.set_status(self.a,t.pk,'done')
        self.check(1,1)
        t.delete()
        self.check(0,0)

class Recovery(TestCase):
    def test_K1(self):
        """После обрыва процесса остаётся только подтверждённая запись."""
        with TemporaryDirectory() as tmp:
            file=Path(tmp)/'crash.sqlite3'
            code="""
import sys,sqlite3,os
from pathlib import Path
c=sqlite3.connect(sys.argv[1])
c.executescript(Path('app/diary.sql').read_text(encoding='utf-8-sig'))
c.execute("PRAGMA synchronous=FULL")
c.execute("INSERT INTO users VALUES(1,'x@x','!',1,1)")
sql="INSERT INTO tasks(user_id,title,due_date) VALUES(1,?,'2028-02-29')"
c.execute(sql,('committed',))
c.commit()
c.execute(sql,('pending',))
os._exit(17)
"""
            r=subprocess.run([sys.executable,'-c',code,str(file)])
            self.assertEqual(r.returncode,17)
            db=sqlite3.connect(file)
            self.assertEqual(db.execute('SELECT title FROM tasks').fetchall(),
                             [('committed',)])
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone(),('ok',))
            db.close()
