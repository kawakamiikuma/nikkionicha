from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from flask_migrate import Migrate
import pytz
from datetime import datetime

db = SQLAlchemy()


# 1. ユーザーテーブルを追加
class User(db.Model):
    #投稿ごとに割り振られるID
    id = db.Column(db.Integer, primary_key=True)
    #ユーザー名
    username = db.Column(db.String(50), unique=True, nullable=False)
    #パスワード
    password = db.Column(db.String(100), nullable=False) # 実際はハッシュ化して保存します
    # ユーザーが書いた投稿一覧
    posts = db.relationship('Post', backref='author', lazy=True)


def get_jst():
    return datetime.now(pytz.timezone('Asia/Tokyo'))
# 2. 日記テーブルに user_id を追加
class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    image_path = db.Column(db.String(200))
    # これ一つにまとめます！
    created_at = db.Column(db.DateTime, default=get_jst)
    
    # 追加：誰の投稿か（ユーザーテーブルへの紐付け）
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    comments = db.relationship('Comment', backref='post', lazy=True)
    user = db.relationship('User', backref='user_posts')
    
    comments = db.relationship('Comment', backref='post', lazy=True, cascade="all, delete-orphan")
    user = db.relationship('User', backref='user_posts', overlaps="author")

# 3. コメントテーブルに user_id を追加
class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(200), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False)
    # 追加：誰のコメントか
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    user = db.relationship('User')