import os
from google import genai
from google.genai import types
from flask import Flask, flash, render_template, request, redirect, url_for, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from database import db, User, Post, Comment, Like
from dotenv import load_dotenv

load_dotenv()

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///nikki.db'
app.config['SECRET_KEY'] = 'super-secret-key'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024
db.init_app(app)

with app.app_context():
    db.create_all()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def login_required():
    return 'user_id' not in session

def get_ai_client():
    api_key = os.getenv('GOOGLE_API_KEY')
    if not api_key:
        return None
    return genai.Client(api_key=api_key)

def ai_auto_comment(title, content):
    """投稿時にAIが自動でコメントを生成"""
    client = get_ai_client()
    if not client:
        return None
    try:
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=f'以下の日記を読んで、温かく共感的な一言コメントを100文字以内で返してください。絵文字を1〜2個使ってOKです。コメントだけ返してください。\n\nタイトル: {title}\n内容: {content}'
        )
        return response.text
    except Exception:
        return None

# ── 認証 ──────────────────────────────────────────────────
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['username'] = user.username
            return redirect(url_for('index'))
        flash('ユーザー名かパスワードが違います。', 'error')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if User.query.filter_by(username=username).first():
            flash('そのユーザー名はすでに使われています。', 'error')
            return render_template('user_register.html')
        new_user = User(username=username, password=generate_password_hash(password))
        db.session.add(new_user)
        db.session.commit()
        flash('登録が完了しました！ログインしてください。', 'success')
        return redirect(url_for('login'))
    return render_template('user_register.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ── 投稿一覧（検索対応） ───────────────────────────────────
@app.route('/')
def index():
    if login_required():
        return redirect(url_for('login'))
    q = request.args.get('q', '').strip()
    query = Post.query.order_by(Post.id.desc())
    if q:
        query = query.filter(Post.title.contains(q) | Post.content.contains(q))
    posts = query.all()
    liked_ids = {l.post_id for l in Like.query.filter_by(user_id=session['user_id']).all()}
    return render_template('index.html', posts=posts, liked_ids=liked_ids, q=q)

# ── マイページ ─────────────────────────────────────────────
@app.route('/mypage')
def mypage():
    if login_required():
        return redirect(url_for('login'))
    current_user = User.query.get(session['user_id'])
    posts = Post.query.filter_by(user_id=session['user_id']).order_by(Post.id.desc()).all()
    liked_ids = {l.post_id for l in Like.query.filter_by(user_id=session['user_id']).all()}
    return render_template('mypage.html', posts=posts, liked_ids=liked_ids, current_user=current_user)

# ── プロフィール編集 ───────────────────────────────────────
@app.route('/profile/edit', methods=['GET', 'POST'])
def edit_profile():
    if login_required():
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    if request.method == 'POST':
        display_name = request.form.get('display_name', '').strip()
        user.display_name = display_name if display_name else None
        bio = request.form.get('bio', '').strip()
        user.bio = bio if bio else None
        # アイコン
        file = request.files.get('avatar')
        if file and file.filename and allowed_file(file.filename):
            filename = 'avatar_' + str(user.id) + '_' + secure_filename(file.filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            user.avatar = filename
        # バナー
        banner = request.files.get('banner')
        if banner and banner.filename and allowed_file(banner.filename):
            filename = 'banner_' + str(user.id) + '_' + secure_filename(banner.filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            banner.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            user.banner = filename
        db.session.commit()
        session['username'] = user.username
        flash('プロフィールを更新しました！', 'success')
        return redirect(url_for('mypage'))
    return render_template('edit_profile.html', user=user)

# ── ユーザープロフィールページ ─────────────────────────────
@app.route('/user/<int:user_id>')
def user_profile(user_id):
    if login_required():
        return redirect(url_for('login'))
    profile_user = User.query.get_or_404(user_id)
    posts = Post.query.filter_by(user_id=user_id).order_by(Post.id.desc()).all()
    return render_template('user_profile.html', profile_user=profile_user, posts=posts)

# ── 新規投稿（AI自動コメント付き） ────────────────────────
@app.route('/new_post', methods=['GET', 'POST'])
def new_post():
    if login_required():
        return redirect(url_for('login'))
    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']
        image_path = None
        file = request.files.get('image')
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            image_path = filename
        # AIコメント生成
        ai_comment = ai_auto_comment(title, content)
        post = Post(title=title, content=content, image_path=image_path,
                    user_id=session['user_id'], ai_comment=ai_comment)
        db.session.add(post)
        db.session.commit()
        flash('日記を投稿しました！', 'success')
        return redirect(url_for('index'))
    return render_template('new_post.html')

# ── 編集 ───────────────────────────────────────────────────
@app.route('/edit/<int:post_id>', methods=['GET', 'POST'])
def edit_post(post_id):
    if login_required():
        return redirect(url_for('login'))
    post = Post.query.get_or_404(post_id)
    if post.user_id != session['user_id']:
        flash('他の人の日記は編集できません。', 'error')
        return redirect(url_for('index'))
    if request.method == 'POST':
        post.title = request.form['title']
        post.content = request.form['content']
        file = request.files.get('image')
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            post.image_path = filename
        db.session.commit()
        flash('日記を更新しました！', 'success')
        return redirect(url_for('mypage'))
    return render_template('edit_post.html', post=post)

# ── 削除 ───────────────────────────────────────────────────
@app.route('/delete/<int:post_id>', methods=['POST'])
def delete_post(post_id):
    if login_required():
        return redirect(url_for('login'))
    post = Post.query.get_or_404(post_id)
    if post.user_id != session['user_id']:
        flash('他の人の日記は削除できません。', 'error')
        return redirect(url_for('index'))
    db.session.delete(post)
    db.session.commit()
    flash('日記を削除しました。', 'success')
    return redirect(url_for('mypage'))

# ── いいね（AJAX対応） ─────────────────────────────────────
@app.route('/like/<int:post_id>', methods=['POST'])
def like_post(post_id):
    if login_required():
        return jsonify({'error': 'ログインが必要です'}), 401
    existing = Like.query.filter_by(post_id=post_id, user_id=session['user_id']).first()
    if existing:
        db.session.delete(existing)
        liked = False
    else:
        db.session.add(Like(post_id=post_id, user_id=session['user_id']))
        liked = True
    db.session.commit()
    count = Like.query.filter_by(post_id=post_id).count()
    return jsonify({'liked': liked, 'count': count})

# ── AI: 続き・改善案の提案（API） ─────────────────────────
@app.route('/api/ai_suggest', methods=['POST'])
def ai_suggest():
    if login_required():
        return jsonify({'error': 'ログインが必要です'}), 401
    client = get_ai_client()
    if not client:
        return jsonify({'error': 'APIキーが設定されていません'}), 500
    data = request.get_json()
    title = data.get('title', '')
    content = data.get('content', '')
    mode = data.get('mode', 'continue')  # 'continue' or 'improve'
    if mode == 'continue':
        prompt = f'以下の日記の続きを150文字程度で自然に書いてください。続きの文章だけ返してください。\n\nタイトル: {title}\n内容: {content}'
    else:
        prompt = f'以下の日記をより読みやすく感情豊かに改善した版を200文字以内で書いてください。改善した文章だけ返してください。\n\nタイトル: {title}\n内容: {content}'
    try:
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=prompt
        )
        return jsonify({'result': response.text})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ── コメント投稿（不適切発言フィルター付き） ───────────────
def keyword_filter(text):
    """キーワードによる簡易フィルター（常に実行）"""
    ng_words = [
        '死ね', 'しね', '氏ね', 'シネ', '殺す', 'ころす', 'コロス', '殺せ',
        'バカ', 'ばか', 'アホ', 'あほ', 'クソ', 'くそ', 'うざい', 'ウザい', 'ウザイ',
        'きもい', 'キモい', 'キモイ', '消えろ', 'きえろ', 'ゴミ', 'ごみ',
        'カス', 'かす', 'クズ', 'くず', '最悪', 'サイテー', 'さいてー',
        '黙れ', 'だまれ', 'うせろ', 'ウセロ'
    ]
    return any(w in text for w in ng_words)

def is_inappropriate(text):
    """キーワード＋AIの2段階フィルター"""
    # まずキーワードフィルターで確認（APIエラーに関係なく確実にブロック）
    if keyword_filter(text):
        return True
    # 次にAIフィルターで確認
    client = get_ai_client()
    if not client:
        return False
    try:
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=f'以下のコメントに暴言・誹謗中傷・差別的表現・不適切な内容が含まれていますか？「不適切」か「適切」のどちらか1単語のみ答えてください。\n\n「{text}」'
        )
        return '不適切' in response.text
    except Exception as e:
        # AIが使えない場合はキーワードフィルターのみで判定済みなのでFalse
        print("AIフィルターエラー:", e)
        return False

@app.route('/api/comment/<int:post_id>', methods=['POST'])
def add_comment(post_id):
    if login_required():
        return jsonify({'error': 'ログインが必要です'}), 401
    post = Post.query.get_or_404(post_id)
    data = request.get_json()
    text = data.get('text', '').strip()
    if not text:
        return jsonify({'error': 'コメントを入力してください'}), 400
    if len(text) > 200:
        return jsonify({'error': '200文字以内で入力してください'}), 400
    if is_inappropriate(text):
        return jsonify({'error': '⚠️ 不適切な表現が含まれているため送信できません'}), 400
    comment = Comment(text=text, post_id=post_id, user_id=session['user_id'])
    db.session.add(comment)
    db.session.commit()
    count = Comment.query.filter_by(post_id=post_id).count()
    user = User.query.get(session['user_id'])
    avatar_url = url_for('static', filename='uploads/' + user.avatar) if user.avatar else None
    return jsonify({
        'comment_id': comment.id,
        'username': session['username'],
        'display_name': user.display_name or user.username,
        'avatar_url': avatar_url,
        'text': text,
        'count': count,
        'is_post_owner': post.user_id == session['user_id']
    })

@app.route('/api/comment/delete/<int:comment_id>', methods=['POST'])
def delete_comment(comment_id):
    if login_required():
        return jsonify({'error': 'ログインが必要です'}), 401
    comment = Comment.query.get_or_404(comment_id)
    post = Post.query.get_or_404(comment.post_id)
    if post.user_id != session['user_id']:
        return jsonify({'error': '削除権限がありません'}), 403
    db.session.delete(comment)
    db.session.commit()
    count = Comment.query.filter_by(post_id=post.id).count()
    return jsonify({'success': True, 'count': count})

# ── AIチャット（API） ──────────────────────────────────────
@app.route('/chat')
def chat():
    if login_required():
        return redirect(url_for('login'))
    return render_template('chat.html')

@app.route('/api/chat', methods=['POST'])
def api_chat():
    if login_required():
        return jsonify({'error': 'ログインが必要です'}), 401
    client = get_ai_client()
    if not client:
        return jsonify({'error': 'AIキーが設定されていません'}), 500
    data = request.get_json()
    messages = data.get('messages', [])
    user_message = messages[-1].get('content') if messages else ''
    system_prompt = 'あなたは優しい日記アプリのAIアシスタントです。ユーザーの悩みや日常の話を温かく聞いて、共感的に返答してください。返答は200文字以内で簡潔に。'
    try:
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=user_message,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                max_output_tokens=300
            )
        )
        return jsonify({'result': response.text})
    except Exception as e:
        print(f"エラー発生: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)