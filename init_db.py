import sqlite3
import os

# Удаляем старую БД, чтобы избежать конфликтов с предыдущими запусками
if os.path.exists('database.db'):
    os.remove('database.db')

conn = sqlite3.connect('database.db')
with open('schema.sql') as f:
    conn.executescript(f.read())
cur = conn.cursor()

# Категории (название + описание, как требуется в задании)
cur.execute("INSERT INTO categories (name, description) VALUES (?, ?)", 
            ('Технологии', 'Статьи о программировании, веб-разработке'))
cur.execute("INSERT INTO categories (name, description) VALUES (?, ?)", 
            ('Повседневность', 'Заметки о повседневности'))

# Теги
cur.execute("INSERT INTO tags (name) VALUES (?)", ('python',))
cur.execute("INSERT INTO tags (name) VALUES (?)", ('flask',))
cur.execute("INSERT INTO tags (name) VALUES (?)", ('учеба',))

# Посты
cur.execute("INSERT INTO posts (title, content, category_id) VALUES (?, ?, ?)", 
            ('Первый пост', 'Тест.', 1))
cur.execute("INSERT INTO posts (title, content, category_id) VALUES (?, ?, ?)", 
            ('Суббота крановщика', 'Сегодня делал сальто весь день.', 2))

# Связи пост-тег (многие-ко-многим)
cur.execute("INSERT INTO post_tags (post_id, tag_id) VALUES (?, ?)", (1, 1)) # python
cur.execute("INSERT INTO post_tags (post_id, tag_id) VALUES (?, ?)", (1, 2)) # flask
cur.execute("INSERT INTO post_tags (post_id, tag_id) VALUES (?, ?)", (2, 3)) # учеба

conn.commit()
conn.close()
print("✅ База данных успешно пересоздана и заполнена тестовыми данными!")
