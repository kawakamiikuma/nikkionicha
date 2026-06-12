from flask import Flask
from flask import render_template, request, redirect, url_for
from database import db, User,Post, Comment
from flask import session


app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///nikki.db'
app.secret_key = 'super-secret-key'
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
            return "ログインできません。ユーザー名かパスワードが違います。"
        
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

@app.route('/new_post', methods=['POST'])
def new_post():
    # ログインしているか確認！
    if 'user_id' not in session:
        return "ログインしていないと投稿できません！ <a href='/login'>ログインページへ</a>"
    title = request.form['title']
    content = request.form['content']
    
    # ログインしてる人のIDをsessionから取得して保存！
    new_post = Post(title=title, content=content, user_id=session['user_id'])
    
    db.session.add(new_post)
    db.session.commit()
    return "投稿しました！"

@app.route('/')
def index():
    # すべての投稿を日付の新しい順に取得する
    posts = Post.query.order_by(Post.id.desc()).all() 
    return render_template('index.html', posts=posts)