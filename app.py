import sqlite3
import csv
from io import StringIO
from flask import Flask, render_template, request, url_for, flash, redirect, g, Response
from werkzeug.exceptions import abort

app = Flask(__name__)
app.config['SECRET_KEY'] = 'lab_secret_key'


def get_db_connection():
    conn = sqlite3.connect('database.db')
    #Проверка внешних ключей
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def get_post(post_id):
    conn = get_db_connection()
    post = conn.execute(
        'SELECT p.*, c.name as category_name FROM posts p LEFT JOIN categories c ON p.category_id = c.id WHERE p.id = ?',
        (post_id,)
    ).fetchone()
    conn.close()

    if not post:
        abort(404)

    conn = get_db_connection()
    tags = conn.execute(
        'SELECT t.name FROM tags t JOIN post_tags pt ON t.id = pt.tag_id WHERE pt.post_id = ?',
        (post_id,)
    ).fetchall()
    conn.close()

    #ИСПРАВЛЕНИЕ: конвертируется в dict, чтобы можно было динамически добавить ключ 'tags'
    post = dict(post)
    post['tags'] = [t['name'] for t in tags]
    return post


def get_categories():
    conn = get_db_connection()
    cats = conn.execute('SELECT * FROM categories ORDER BY name').fetchall()
    conn.close()
    return cats


def get_tag_cloud():
    conn = get_db_connection()
    tags = conn.execute(
        'SELECT t.name, COUNT(pt.post_id) as count FROM tags t LEFT JOIN post_tags pt ON t.id = pt.tag_id GROUP BY t.id ORDER BY count DESC').fetchall()
    conn.close()
    return tags


@app.context_processor
def inject_globals():
    return dict(categories=get_categories(), tag_cloud=get_tag_cloud())


@app.route('/')
def index():
    cat_id = request.args.get('category', type=int)
    query = request.args.get('q', '').strip()

    conn = get_db_connection()
    base_sql = '''SELECT p.*, c.name as category_name
                  FROM posts p \
                           LEFT JOIN categories c ON p.category_id = c.id
                  WHERE 1 = 1'''
    params = []

    if query:
        base_sql += ' AND (p.title LIKE ? OR p.content LIKE ?)'
        params.extend([f'%{query}%', f'%{query}%'])

    if cat_id:
        base_sql += ' AND p.category_id = ?'
        params.append(cat_id)

    base_sql += ' ORDER BY p.created DESC'

    posts = conn.execute(base_sql, params).fetchall()

    cat_name = None
    cat_desc = None
    if cat_id:
        cat = conn.execute('SELECT name, description FROM categories WHERE id = ?', (cat_id,)).fetchone()
        if cat:
            cat_name = cat['name']
            cat_desc = cat['description']

    conn.close()
    return render_template('index.html', posts=posts, current_category=cat_id, cat_name=cat_name, cat_desc=cat_desc,
                           search_query=query)


@app.route('/<int:post_id>')
def post(post_id):
    return render_template('post.html', post=get_post(post_id))


@app.route('/tag/<tag_name>')
def tag_posts(tag_name):
    conn = get_db_connection()
    posts = conn.execute(
        'SELECT p.*, c.name as category_name FROM posts p LEFT JOIN categories c ON p.category_id = c.id JOIN post_tags pt ON p.id = pt.post_id JOIN tags t ON pt.tag_id = t.id WHERE t.name = ? ORDER BY p.created DESC',
        (tag_name,)).fetchall()
    conn.close()
    return render_template('index.html', posts=posts, active_tag=tag_name, current_category=None)


@app.route('/create', methods=('GET', 'POST'))
def create():
    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']
        cat_id = request.form.get('category_id')
        tags_input = request.form.get('tags', '')

        if not title:
            flash('Заголовок обязателен!')
        else:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute('INSERT INTO posts (title, content, category_id) VALUES (?, ?, ?)',
                        (title, content, cat_id if cat_id else None))
            pid = cur.lastrowid
            for tag in [t.strip().lower() for t in tags_input.split(',') if t.strip()]:
                cur.execute('INSERT OR IGNORE INTO tags (name) VALUES (?)', (tag,))
                cur.execute('SELECT id FROM tags WHERE name = ?', (tag,))
                tid = cur.fetchone()['id']
                cur.execute('INSERT INTO post_tags (post_id, tag_id) VALUES (?, ?)', (pid, tid))
            conn.commit()
            conn.close()
            return redirect(url_for('index'))
    return render_template('create.html')


@app.route('/<int:id>/edit', methods=('GET', 'POST'))
def edit(id):
    p = get_post(id)
    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']
        cat_id = request.form.get('category_id')
        tags_input = request.form.get('tags', '')

        if not title:
            flash('Заголовок обязателен!')
        else:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute('UPDATE posts SET title = ?, content = ?, category_id = ? WHERE id = ?',
                        (title, content, cat_id if cat_id else None, id))
            cur.execute('DELETE FROM post_tags WHERE post_id = ?', (id,))
            for tag in [t.strip().lower() for t in tags_input.split(',') if t.strip()]:
                cur.execute('INSERT OR IGNORE INTO tags (name) VALUES (?)', (tag,))
                cur.execute('SELECT id FROM tags WHERE name = ?', (tag,))
                tid = cur.fetchone()['id']
                cur.execute('INSERT INTO post_tags (post_id, tag_id) VALUES (?, ?)', (id, tid))
            conn.commit()
            conn.close()
            return redirect(url_for('index'))
    return render_template('edit.html', post=p)


@app.route('/<int:id>/delete', methods=('POST',))
def delete(id):
    get_post(id)
    conn = get_db_connection()
    conn.execute('DELETE FROM posts WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    flash('Пост удалён.')
    return redirect(url_for('index'))


@app.route('/export/csv')
def export_csv():
    conn = get_db_connection()
    posts = conn.execute('''SELECT p.title, p.content, p.created, c.name as category
                            FROM posts p
                                     LEFT JOIN categories c ON p.category_id = c.id
                            ORDER BY p.created DESC''').fetchall()
    conn.close()

    output = StringIO()
    # Добавляем BOM для корректного открытия в Excel
    output.write('\ufeff')  # Это BOM маркер

    writer = csv.writer(output, delimiter=';')
    writer.writerow(['Заголовок', 'Содержание', 'Дата создания', 'Категория'])
    for p in posts:
        writer.writerow([p['title'], p['content'], p['created'], p['category'] or ''])

    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': 'attachment;filename=posts.csv'}
    )


@app.route('/export/csv/<int:post_id>')
def export_single_csv(post_id):
    conn = get_db_connection()
    post = conn.execute('''SELECT p.title, p.content, p.created, c.name as category
                           FROM posts p
                                    LEFT JOIN categories c ON p.category_id = c.id
                           WHERE p.id = ?''', (post_id,)).fetchone()
    conn.close()

    if not post:
        abort(404)

    output = StringIO()
    output.write('\ufeff')  # BOM для корректного открытия в Excel
    writer = csv.writer(output, delimiter=';')
    writer.writerow(['Заголовок', 'Содержание', 'Дата создания', 'Категория'])
    writer.writerow([post['title'], post['content'], post['created'], post['category'] or ''])

    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': f'attachment;filename=post_{post_id}.csv'}
    )

if __name__ == '__main__':
    app.run(debug=True)
