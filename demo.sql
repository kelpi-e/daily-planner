BEGIN IMMEDIATE;
INSERT INTO users(email,password) VALUES ('demo@example.test','!');
INSERT INTO tasks(user_id,title,due_date)
SELECT id,'Подготовить доклад',date('now') FROM users WHERE email='demo@example.test';
INSERT INTO notes(user_id,title,note_date)
SELECT id,'Идеи',date('now') FROM users WHERE email='demo@example.test';
COMMIT;
