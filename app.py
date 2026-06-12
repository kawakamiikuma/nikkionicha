from flask import Flask
from flask import render_template, request, redirect, url_for
from database import db, User,Post, Comment


app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///nikki.db'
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
        
        # TODO: ここでDBのUserテーブルを検索して、ログイン判定を行う処理を書く
        
        return 
        
    return render_template('login.html')

@app.route('/user_register', methods=['GET', 'POST'])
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