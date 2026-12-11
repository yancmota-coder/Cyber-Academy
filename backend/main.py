import os, sqlite3, secrets, hashlib, hmac
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

BASE = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv('CYBER_ACADEMY_DB', BASE / 'cyber_academy.db'))
app = FastAPI(title='Cyber Academy API', version='0.3.0', description='API educacional da Cyber Academy')
app.add_middleware(CORSMiddleware, allow_origins=os.getenv('CORS_ORIGINS','http://localhost:5173,http://127.0.0.1:5173').split(','), allow_credentials=True, allow_methods=['*'], allow_headers=['*'])

def db():
    con = sqlite3.connect(DB_PATH); con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    return con

def hash_password(password: str, salt: Optional[bytes]=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 240000)
    return salt.hex() + ':' + digest.hex()

def verify_password(password: str, stored: str):
    try:
        salt_hex, digest_hex = stored.split(':',1)
        return hmac.compare_digest(hash_password(password, bytes.fromhex(salt_hex)).split(':',1)[1], digest_hex)
    except Exception: return False

def init_db():
    con=db()
    con.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'student', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS materials(id INTEGER PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL, level TEXT NOT NULL, duration TEXT NOT NULL, description TEXT NOT NULL, body TEXT NOT NULL, published INTEGER NOT NULL DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS favorites(user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, material_id INTEGER NOT NULL REFERENCES materials(id) ON DELETE CASCADE, PRIMARY KEY(user_id,material_id));
    CREATE TABLE IF NOT EXISTS progress(user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, material_id INTEGER NOT NULL REFERENCES materials(id) ON DELETE CASCADE, completed INTEGER NOT NULL DEFAULT 0, updated_at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(user_id,material_id));
    CREATE TABLE IF NOT EXISTS quiz_results(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, score INTEGER NOT NULL, total INTEGER NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    ''')
    admin_user=os.getenv('ADMIN_USERNAME','admin'); admin_pass=os.getenv('ADMIN_PASSWORD','')
    if admin_pass:
        existing=con.execute('SELECT id FROM users WHERE username=?',(admin_user,)).fetchone()
        if not existing: con.execute('INSERT INTO users(username,email,password_hash,role) VALUES(?,?,?,?)',(admin_user,'admin@cyberacademy.local',hash_password(admin_pass),'admin'))
    con.commit(); con.close()
init_db()

class RegisterIn(BaseModel):
    username:str=Field(min_length=3,max_length=32,pattern=r'^[a-zA-Z0-9_.-]+$')
    email:str=Field(min_length=5,max_length=160)
    password:str=Field(min_length=10,max_length=128)
class LoginIn(BaseModel): username:str; password:str
class MaterialIn(BaseModel):
    title:str=Field(min_length=3,max_length=160); category:str=Field(min_length=2,max_length=60)
    level:str='Iniciante'; duration:str='20 min'; description:str=Field(min_length=5,max_length=500)
    body:list[str]=Field(min_length=1); published:bool=True
class ProgressIn(BaseModel): completed:bool=True
class QuizIn(BaseModel): score:int=Field(ge=0); total:int=Field(gt=0)

def current_user(authorization: Optional[str]=Header(default=None)):
    if not authorization or not authorization.lower().startswith('bearer '): raise HTTPException(401,'Faça login para continuar.')
    token=authorization.split(' ',1)[1].strip(); con=db()
    row=con.execute('SELECT u.id,u.username,u.email,u.role FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=?',(token,)).fetchone(); con.close()
    if not row: raise HTTPException(401,'Sessão inválida. Entre novamente.')
    return dict(row)
def admin_user(user=Depends(current_user)):
    if user['role']!='admin': raise HTTPException(403,'Acesso exclusivo para administradores.')
    return user

def material_dict(r):
    d=dict(r); d['body']=__import__('json').loads(d['body']); d['published']=bool(d['published']); return d

@app.get('/api/health')
def health(): return {'status':'ok','version':'0.3.0'}
@app.post('/api/auth/register',status_code=201)
def register(data:RegisterIn):
    con=db()
    try:
        cur=con.execute('INSERT INTO users(username,email,password_hash) VALUES(?,?,?)',(data.username,data.email.lower(),hash_password(data.password)))
        uid=cur.lastrowid; token=secrets.token_urlsafe(40); con.execute('INSERT INTO sessions(token,user_id) VALUES(?,?)',(token,uid)); con.commit()
        return {'token':token,'user':{'id':uid,'username':data.username,'email':data.email.lower(),'role':'student'}}
    except sqlite3.IntegrityError: raise HTTPException(409,'Nome de usuário ou e-mail já cadastrado.')
    finally: con.close()
@app.post('/api/auth/login')
def login(data:LoginIn):
    con=db(); row=con.execute('SELECT * FROM users WHERE username=? OR email=?',(data.username,data.username.lower())).fetchone()
    if not row or not verify_password(data.password,row['password_hash']): con.close(); raise HTTPException(401,'Usuário ou senha incorretos.')
    token=secrets.token_urlsafe(40); con.execute('INSERT INTO sessions(token,user_id) VALUES(?,?)',(token,row['id'])); con.commit(); con.close()
    return {'token':token,'user':{'id':row['id'],'username':row['username'],'email':row['email'],'role':row['role']}}
@app.post('/api/auth/logout')
def logout(user=Depends(current_user), authorization:Optional[str]=Header(default=None)):
    con=db(); con.execute('DELETE FROM sessions WHERE token=?',(authorization.split(' ',1)[1],)); con.commit(); con.close(); return {'ok':True}
@app.get('/api/me')
def me(user=Depends(current_user)): return user
@app.get('/api/materials')
def list_materials(user=Depends(current_user)):
    con=db(); rows=con.execute('SELECT * FROM materials WHERE published=1 ORDER BY category,title').fetchall(); con.close(); return [material_dict(r) for r in rows]
@app.get('/api/admin/materials')
def admin_list_materials(user=Depends(admin_user)):
    con=db(); rows=con.execute('SELECT * FROM materials ORDER BY id DESC').fetchall(); con.close(); return [material_dict(r) for r in rows]
@app.post('/api/admin/materials',status_code=201)
def create_material(data:MaterialIn,user=Depends(admin_user)):
    import json
    con=db(); cur=con.execute('INSERT INTO materials(title,category,level,duration,description,body,published) VALUES(?,?,?,?,?,?,?)',(data.title,data.category,data.level,data.duration,data.description,json.dumps(data.body,ensure_ascii=False),int(data.published))); con.commit(); row=con.execute('SELECT * FROM materials WHERE id=?',(cur.lastrowid,)).fetchone(); con.close(); return material_dict(row)
@app.put('/api/admin/materials/{material_id}')
def update_material(material_id:int,data:MaterialIn,user=Depends(admin_user)):
    import json
    con=db(); cur=con.execute('UPDATE materials SET title=?,category=?,level=?,duration=?,description=?,body=?,published=? WHERE id=?',(data.title,data.category,data.level,data.duration,data.description,json.dumps(data.body,ensure_ascii=False),int(data.published),material_id))
    if not cur.rowcount: con.close(); raise HTTPException(404,'Material não encontrado.')
    con.commit(); row=con.execute('SELECT * FROM materials WHERE id=?',(material_id,)).fetchone(); con.close(); return material_dict(row)
@app.delete('/api/admin/materials/{material_id}')
def delete_material(material_id:int,user=Depends(admin_user)):
    con=db(); cur=con.execute('DELETE FROM materials WHERE id=?',(material_id,)); con.commit(); con.close()
    if not cur.rowcount: raise HTTPException(404,'Material não encontrado.')
    return {'deleted':True}
@app.get('/api/favorites')
def get_favorites(user=Depends(current_user)):
    con=db(); rows=con.execute('SELECT m.* FROM favorites f JOIN materials m ON m.id=f.material_id WHERE f.user_id=?',(user['id'],)).fetchall(); con.close(); return [material_dict(r) for r in rows]
@app.put('/api/favorites/{material_id}')
def set_favorite(material_id:int, data:ProgressIn, user=Depends(current_user)):
    con=db(); exists=con.execute('SELECT id FROM materials WHERE id=?',(material_id,)).fetchone()
    if not exists: con.close(); raise HTTPException(404,'Material não encontrado.')
    if data.completed: con.execute('INSERT OR IGNORE INTO favorites(user_id,material_id) VALUES(?,?)',(user['id'],material_id))
    else: con.execute('DELETE FROM favorites WHERE user_id=? AND material_id=?',(user['id'],material_id))
    con.commit(); con.close(); return {'favorite':data.completed}
@app.put('/api/progress/{material_id}')
def set_progress(material_id:int,data:ProgressIn,user=Depends(current_user)):
    con=db(); exists=con.execute('SELECT id FROM materials WHERE id=?',(material_id,)).fetchone()
    if not exists: con.close(); raise HTTPException(404,'Material não encontrado.')
    con.execute('INSERT INTO progress(user_id,material_id,completed) VALUES(?,?,?) ON CONFLICT(user_id,material_id) DO UPDATE SET completed=excluded.completed,updated_at=CURRENT_TIMESTAMP',(user['id'],material_id,int(data.completed))); con.commit(); con.close(); return {'completed':data.completed}
@app.get('/api/progress')
def get_progress(user=Depends(current_user)):
    con=db(); rows=con.execute('SELECT material_id,completed,updated_at FROM progress WHERE user_id=?',(user['id'],)).fetchall(); con.close(); return [dict(r) for r in rows]
@app.post('/api/quiz-results',status_code=201)
def save_quiz(data:QuizIn,user=Depends(current_user)):
    if data.score>data.total: raise HTTPException(422,'A pontuação não pode superar o total.')
    con=db(); con.execute('INSERT INTO quiz_results(user_id,score,total) VALUES(?,?,?)',(user['id'],data.score,data.total)); con.commit(); con.close(); return {'saved':True}
@app.get('/api/dashboard')
def dashboard(user=Depends(current_user)):
    con=db(); total=con.execute('SELECT COUNT(*) n FROM materials WHERE published=1').fetchone()['n']; done=con.execute('SELECT COUNT(*) n FROM progress WHERE user_id=? AND completed=1',(user['id'],)).fetchone()['n']; fav=con.execute('SELECT COUNT(*) n FROM favorites WHERE user_id=?',(user['id'],)).fetchone()['n']; last=con.execute('SELECT score,total,created_at FROM quiz_results WHERE user_id=? ORDER BY id DESC LIMIT 1',(user['id'],)).fetchone(); con.close()
    return {'materials':total,'completed':done,'favorites':fav,'last_quiz':dict(last) if last else None}
@app.get('/api/admin/overview')
def admin_overview(user=Depends(admin_user)):
    con=db(); out={'users':con.execute('SELECT COUNT(*) n FROM users').fetchone()['n'],'materials':con.execute('SELECT COUNT(*) n FROM materials').fetchone()['n'],'published':con.execute('SELECT COUNT(*) n FROM materials WHERE published=1').fetchone()['n'],'quiz_attempts':con.execute('SELECT COUNT(*) n FROM quiz_results').fetchone()['n']}; con.close(); return out
