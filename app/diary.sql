CREATE TABLE roles(id INTEGER PRIMARY KEY,code TEXT UNIQUE NOT NULL CHECK(code IN ('user','admin')));
INSERT INTO roles VALUES(1,'user'),(2,'admin');
CREATE TABLE users(id INTEGER PRIMARY KEY,
email TEXT UNIQUE NOT NULL CHECK(length(email) BETWEEN 3 AND 254 AND email=lower(email)),
password TEXT NOT NULL CHECK(length(password)>0),
role_id INTEGER NOT NULL DEFAULT 1 REFERENCES roles(id) ON UPDATE CASCADE ON DELETE RESTRICT,
is_active BOOL NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)));
CREATE TABLE tasks(id INTEGER PRIMARY KEY,
user_id INTEGER NOT NULL REFERENCES users(id) ON UPDATE CASCADE ON DELETE CASCADE,
title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 200),
description TEXT NOT NULL DEFAULT '',due_date TEXT NOT NULL CHECK(date(due_date,'+0 days') IS due_date),status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','done')),completed_at TEXT,CHECK(status='done' OR completed_at IS NULL));
CREATE TABLE events(id INTEGER PRIMARY KEY,
user_id INTEGER NOT NULL REFERENCES users(id) ON UPDATE CASCADE ON DELETE CASCADE,
title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 200),
starts_at TEXT NOT NULL CHECK(datetime(starts_at,'+0 seconds') IS starts_at),ends_at TEXT NOT NULL CHECK(datetime(ends_at,'+0 seconds') IS ends_at AND ends_at>starts_at),location TEXT NOT NULL DEFAULT '');
CREATE TABLE notes(id INTEGER PRIMARY KEY,
user_id INTEGER NOT NULL REFERENCES users(id) ON UPDATE CASCADE ON DELETE CASCADE,
title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 200),
body TEXT NOT NULL DEFAULT '',note_date TEXT NOT NULL CHECK(date(note_date,'+0 days') IS note_date));
CREATE TABLE daily_stats(report_date TEXT PRIMARY KEY NOT NULL CHECK(date(report_date,'+0 days') IS report_date),
users_count INTEGER NOT NULL CHECK(users_count>=0),
tasks_count INTEGER NOT NULL CHECK(tasks_count>=0),
done_count INTEGER NOT NULL CHECK(done_count BETWEEN 0 AND tasks_count),
events_count INTEGER NOT NULL CHECK(events_count>=0),
notes_count INTEGER NOT NULL CHECK(notes_count>=0));
CREATE INDEX ix_users_role ON users(role_id);
CREATE INDEX ix_tasks_day ON tasks(user_id,due_date);
CREATE INDEX ix_tasks_status ON tasks(user_id,status,due_date);
CREATE INDEX ix_events_start ON events(user_id,starts_at);
CREATE INDEX ix_notes_day ON notes(user_id,note_date);
CREATE VIEW v_entries AS
SELECT user_id,id,'task' AS kind,title,description AS body,due_date AS day,status FROM tasks
UNION ALL SELECT user_id,id,'event',title,location,date(starts_at),NULL FROM events
UNION ALL SELECT user_id,id,'note',title,body,note_date,NULL FROM notes;
CREATE VIEW v_task_stats AS
SELECT u.id AS user_id,count(t.id) AS total,
coalesce(sum(t.status='done'),0) AS done
FROM users u LEFT JOIN tasks t ON t.user_id=u.id
GROUP BY u.id;
CREATE TRIGGER task_done_insert AFTER INSERT ON tasks
WHEN NEW.status='done' AND NEW.completed_at IS NULL
BEGIN UPDATE tasks SET completed_at=CURRENT_TIMESTAMP
WHERE id=NEW.id; END;
CREATE TRIGGER task_done_update AFTER UPDATE OF status ON tasks
WHEN NEW.status='done' AND OLD.status<>'done'
BEGIN UPDATE tasks SET completed_at=CURRENT_TIMESTAMP
WHERE id=NEW.id; END;
