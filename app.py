from flask import Flask
from flask import flash
from flask import render_template, request, redirect, url_for
from database import db, User,Post, Comment
from flask import session
from flask_migrate import Migrate
import pytz
from datetime import datetime

JST = pytz.timezone('Asia/Tokyo')
now_jst = datetime.now(JST)


app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///nikki.db'
app.secret_key = 'super-secret-key'
migrate = Migrate(app, db)
db.init_app(app)


with app.app_context():
    db.create_all()

# ログインページを表示するルート
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # ここでフォームから送られてきた username と password を受け取る
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.password == password:
            session['user_id'] = user.id  # ここでやっと user.id が使える！
            return redirect(url_for('index'))
        else:
            return "ログインできません。ユーザー名かパスワードが違います。<a href='/login'>ログインページへ</a>"
        
        # TODO: ここでDBのUserテーブルを検索して、ログイン判定を行う処理を書く
        
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        # 新しいユーザーを作成
        new_user = User(username=username, password=password)
        
        # データベースに保存
        db.session.add(new_user)
        db.session.commit()
        
        return redirect(url_for('login'))
        
    return render_template('user_register.html')

@app.route('/new_post', methods=['GET', 'POST'])
def new_post():
    # ログインチェック
    if 'user_id' not in session:
        return "ログインしていないと投稿できません！ <a href='/login'>ログインページへ</a>"

    # POSTメソッド（送信ボタンを押したとき）の処理
    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']

        user_id = session['user_id']
        # この投稿の user_id にセッションの値をセットする
        new_post = Post(title=title, content=content, user_id=user_id)
        
        db.session.add(new_post)
        db.session.commit()
        
        flash('日記を投稿しました！')
        return redirect(url_for('index'))
    
    # GETメソッド（ページを表示したとき）の処理
    # ここにしっかり到達することが重要です！
    return render_template('new_post.html')

@app.route('/')
def index():
    # すべての投稿を日付の新しい順に取得する
    posts = Post.query.order_by(Post.id.desc()).all() 
    return render_template('index.html', posts=posts)


@app.route('/post/<int:post_id>/comment', methods=['POST'])
def add_comment(post_id):
    if 'user_id' not in session:
        return "ログインしてください"
    
    comment_text = request.form['text']
    new_comment = Comment(text=comment_text, post_id=post_id, user_id=session['user_id'])
    
    db.session.add(new_comment)
    db.session.commit()
    
    return redirect(url_for('index'))

# 1. 削除確認ページを表示
@app.route('/post/<int:post_id>/delete', methods=['GET'])
def confirm_delete(post_id):
    post = Post.query.get_or_404(post_id)
    # 本人かどうかチェック
    if session.get('user_id') != post.user_id:
        return "権限がありません！"
    return render_template('delete.html', post=post)

# 2. 実際に削除を実行
@app.route('/post/<int:post_id>/delete_confirm', methods=['POST'])
def perform_delete(post_id):
    post = Post.query.get_or_404(post_id)
    if session.get('user_id') == post.user_id:
        db.session.delete(post)
        db.session.commit()
        flash('日記を削除しました。')
    return redirect(url_for('index'))

@app.route('/logout')
def logout():
    # sessionから 'user_id' を取り除いて空にする
    session.pop('user_id', None)
    return redirect(url_for('login'))