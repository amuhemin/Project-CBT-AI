"""CBT-AI V3 Web - Flask backend. Data JSON compatible with the terminal edition."""
from __future__ import annotations
import json, os, threading, time, secrets, string, tempfile
from datetime import datetime
from functools import wraps
from pathlib import Path
from flask import Flask, jsonify, request, session, render_template
from werkzeug.security import generate_password_hash, check_password_hash

BASE = Path(__file__).resolve().parent
DB_FILE = Path(os.environ.get('CBT_DB_FILE', BASE / 'cbt_ai_data.json'))
LOCK = threading.RLock()
app = Flask(__name__)
app.secret_key = os.environ.get('CBT_SECRET_KEY', 'ganti-secret-key-sebelum-deploy-' + secrets.token_hex(16))
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE','0')=='1', PERMANENT_SESSION_LIFETIME=60*60*8)


def load_db():
    with LOCK:
        if not DB_FILE.exists():
            raise RuntimeError(f'File data tidak ditemukan: {DB_FILE}')
        with DB_FILE.open(encoding='utf-8') as f: db=json.load(f)
        for key in ('users','questions','exams','payments','results','registrationRequests'):
            db.setdefault(key, [])
        for key in ('tokenAttempts','answerDrafts','doubtDrafts','activeExams','tokenLog'):
            db.setdefault(key,{})
        # Upgrade old plaintext passwords in-place; preserve all user records and credentials.
        changed=False
        for u in db['users']:
            pw=u.get('password','')
            if pw and not str(pw).startswith(('pbkdf2:','scrypt:')):
                u['password']=generate_password_hash(str(pw)); changed=True
        if changed: save_db(db)
        return db


def save_db(db):
    DB_FILE.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='cbt-',suffix='.json',dir=str(DB_FILE.parent))
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(db,f,ensure_ascii=False,indent=2); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,DB_FILE)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def response(data=None, status=200, message=None):
    body={'ok':status<400}
    if message is not None: body['message']=message
    if data is not None: body['data']=data
    return jsonify(body),status


def fail(message,status=400): return response(message=message,status=status)
def now_text(): return datetime.now().strftime('%d %b %Y %H:%M')
def next_id(rows): return max([int(x.get('id',0)) for x in rows if str(x.get('id','')).isdigit()]+[0])+1
def token(): return 'CBT-' + ''.join(secrets.choice(string.ascii_uppercase+string.digits) for _ in range(8))
def public_user(u): return {k:u.get(k) for k in ('id','name','username','role','approved') if k in u}
def current_user(db=None):
    db=db or load_db(); uid=session.get('uid')
    return next((u for u in db['users'] if u['id']==uid),None)
def login_required(fn):
    @wraps(fn)
    def w(*a,**kw):
        u=current_user()
        if not u: return fail('Silakan login terlebih dahulu.',401)
        return fn(*a,**kw)
    return w
def roles(*allowed):
    def deco(fn):
        @wraps(fn)
        @login_required
        def w(*a,**kw):
            u=current_user()
            if u['role'] not in allowed: return fail('Anda tidak memiliki izin untuk tindakan ini.',403)
            return fn(*a,**kw)
        return w
    return deco
def owned_exam(db,eid,u): return next((e for e in db['exams'] if str(e['id'])==str(eid) and e.get('owner')==u['id']),None)
def exam_questions(db,e): return [q for q in db['questions'] if q['id'] in e.get('questionIds',[]) and q.get('owner')==e.get('owner')]
def payment_for(db,student,eid): return next((p for p in reversed(db['payments']) if p.get('student')==student and str(p.get('examId'))==str(eid)),None)
def result_for(db,student,eid): return next((r for r in db['results'] if r.get('student')==student and str(r.get('examId'))==str(eid) and not r.get('demo')),None)

@app.get('/')
def home(): return render_template('index.html')
@app.get('/health')
def health(): return response({'status':'healthy','storage':'json','timestamp':int(time.time())})

@app.post('/api/register')
def register():
    d=request.get_json(silent=True) or {}; sid=str(d.get('id','')).strip().upper(); name=str(d.get('name','')).strip(); username=str(d.get('username','')).strip(); password=str(d.get('password',''))
    if not all((sid,name,username,password)): return fail('ID, nama, username, dan password wajib diisi.')
    if len(password)<6: return fail('Password minimal 6 karakter.')
    with LOCK:
        db=load_db()
        if any(u['id'].lower()==sid.lower() or u['username'].lower()==username.lower() for u in db['users']): return fail('ID atau username sudah digunakan.',409)
        db['users'].append({'id':sid,'name':name,'username':username,'password':generate_password_hash(password),'role':'mahasiswa','approved':False})
        save_db(db)
    return response(message='Pendaftaran berhasil dikirim. Tunggu persetujuan Admin Keuangan.',status=201)

@app.post('/api/login')
def login():
    d=request.get_json(silent=True) or {}; username=str(d.get('username','')).strip(); password=str(d.get('password','')); role=d.get('role')
    db=load_db(); u=next((x for x in db['users'] if x.get('username','').lower()==username.lower() and x.get('role')==role),None)
    if not u or not check_password_hash(u.get('password',''),password): return fail('Username, password, atau peran tidak sesuai.',401)
    if role=='mahasiswa' and not u.get('approved',True): return fail('Akun belum disetujui Admin Keuangan.',403)
    session.clear(); session['uid']=u['id']; session.permanent=True
    return response(public_user(u),message='Login berhasil.')
@app.post('/api/logout')
def logout(): session.clear(); return response(message='Logout berhasil.')
@app.get('/api/me')
@login_required
def me(): return response(public_user(current_user()))

@app.get('/api/dashboard')
@login_required
def dashboard():
    db=load_db(); u=current_user(db); role=u['role']
    if role=='dosen':
        es=[e for e in db['exams'] if e.get('owner')==u['id']]; q=[x for x in db['questions'] if x.get('owner')==u['id']]; rs=[r for r in db['results'] if any(e['id']==r['examId'] for e in es)]
        data={'questions':len(q),'exams':len(es),'activeExams':sum(e.get('status')=='Aktif' for e in es),'results':len(rs),'pendingEssays':sum(r.get('status') in ('MENUNGGU PENILAIAN','Perlu diperiksa') for r in rs if not r.get('demo'))}
    elif role=='mahasiswa':
        ps=[p for p in db['payments'] if p.get('student')==u['id']]; rs=[r for r in db['results'] if r.get('student')==u['id']]
        data={'activeExams':sum(e.get('status')=='Aktif' for e in db['exams']),'payments':len(ps),'pendingPayments':sum(p.get('status')=='Menunggu' for p in ps),'results':len(rs)}
    else:
        ps=db['payments']; pending=[x for x in db['users'] if x.get('role')=='mahasiswa' and not x.get('approved',True)]
        data={'pendingStudents':len(pending),'pendingPayments':sum(p.get('status')=='Menunggu' for p in ps),'paidPayments':sum(p.get('status')=='LUNAS' for p in ps),'rejectedPayments':sum(p.get('status')=='Ditolak' for p in ps),'lecturers':sum(x.get('role')=='dosen' for x in db['users'])}
    return response(data)

@app.get('/api/questions')
@roles('dosen')
def list_questions():
    db=load_db(); u=current_user(db); return response([q for q in db['questions'] if q.get('owner')==u['id']])
@app.post('/api/questions')
@roles('dosen')
def create_question():
    d=request.get_json(silent=True) or {}; typ=d.get('type','PG'); text=str(d.get('text','')).strip(); weight=d.get('weight',0); opts=d.get('options',[]); ans=str(d.get('answer','')).upper()
    if not text or typ not in ('PG','ESAI'): return fail('Jenis dan teks soal tidak valid.')
    try: weight=int(weight)
    except: return fail('Bobot harus berupa angka.')
    if weight<0 or weight>10000: return fail('Bobot harus 0 sampai 10000.')
    if typ=='PG' and (not isinstance(opts,list) or not 2<=len(opts)<=4 or not ans or ans not in 'ABCD'[:len(opts)]): return fail('Soal PG memerlukan minimal dua opsi dan kunci jawaban valid.')
    with LOCK:
        db=load_db(); u=current_user(db); q={'id':next_id(db['questions']),'owner':u['id'],'type':typ,'text':text,'options':opts if typ=='PG' else [],'answer':ans if typ=='PG' else '', 'weight':weight}; db['questions'].append(q); save_db(db)
    return response(q,201,'Soal berhasil ditambahkan.')
@app.put('/api/questions/<int:qid>')
@roles('dosen')
def update_question(qid):
    d=request.get_json(silent=True) or {}
    with LOCK:
        db=load_db(); u=current_user(db); q=next((x for x in db['questions'] if x['id']==qid and x.get('owner')==u['id']),None)
        if not q:return fail('Soal tidak ditemukan.',404)
        typ=d.get('type',q['type']); opts=d.get('options',q.get('options',[])); ans=str(d.get('answer',q.get('answer',''))).upper(); text=str(d.get('text',q['text'])).strip()
        try: weight=int(d.get('weight',q['weight']))
        except:return fail('Bobot tidak valid.')
        if typ not in ('PG','ESAI') or not text or weight<0:return fail('Data soal tidak valid.')
        if typ=='PG' and (not isinstance(opts,list) or not 2<=len(opts)<=4 or not ans or ans not in 'ABCD'[:len(opts)]):return fail('Opsi atau kunci jawaban tidak valid.')
        q.update(type=typ,text=text,weight=weight,options=opts if typ=='PG' else [],answer=ans if typ=='PG' else ''); save_db(db)
    return response(q,message='Soal diperbarui.')
@app.delete('/api/questions/<int:qid>')
@roles('dosen')
def delete_question(qid):
    with LOCK:
        db=load_db(); u=current_user(db); q=next((x for x in db['questions'] if x['id']==qid and x.get('owner')==u['id']),None)
        if not q:return fail('Soal tidak ditemukan.',404)
        if any(qid in e.get('questionIds',[]) for e in db['exams']):return fail('Soal masih digunakan ujian. Hapus dari paket ujian terlebih dahulu.',409)
        db['questions'].remove(q); save_db(db)
    return response(message='Soal dihapus.')

@app.get('/api/exams')
@login_required
def list_exams():
    db=load_db(); u=current_user(db)
    if u['role']=='dosen': rows=[e for e in db['exams'] if e.get('owner')==u['id']]
    elif u['role']=='mahasiswa': rows=[e for e in db['exams'] if e.get('status')=='Aktif']
    else: rows=db['exams']
    safe=[]
    for e in rows:
        x=dict(e)
        if u['role']!='dosen': x.pop('token',None)
        safe.append(x)
    return response(safe)
@app.post('/api/exams')
@roles('dosen')
def create_exam():
    d=request.get_json(silent=True) or {}; title=str(d.get('title','')).strip(); ids=d.get('questionIds',[])
    try: duration=int(d.get('duration',0))
    except: duration=0
    if not title or not isinstance(ids,list) or not ids or duration<1 or duration>600:return fail('Judul, soal, dan durasi 1-600 menit wajib valid.')
    with LOCK:
        db=load_db(); u=current_user(db); owned={q['id'] for q in db['questions'] if q.get('owner')==u['id']}
        if not set(ids)<=owned:return fail('Semua soal harus milik dosen yang sedang login.',403)
        exam_token=str(d.get('token','')).strip().upper() or token()
        if any(str(x.get('token','')).upper()==exam_token for x in db['exams']): return fail('Token ujian sudah digunakan.',409)
        e={'id':next_id(db['exams']),'owner':u['id'],'title':title,'token':exam_token,'duration':duration,'status':'Aktif','questionIds':ids}; db['exams'].append(e); save_db(db)
    return response(e,201,'Ujian dibuat. Token ditampilkan hanya kepada dosen pemilik.')
@app.put('/api/exams/<int:eid>')
@roles('dosen')
def update_exam(eid):
    d=request.get_json(silent=True) or {}
    with LOCK:
        db=load_db(); u=current_user(db); e=owned_exam(db,eid,u)
        if not e:return fail('Ujian tidak ditemukan.',404)
        if 'title' in d: e['title']=str(d['title']).strip()
        if 'token' in d:
            new_token_value=str(d['token']).strip().upper()
            if new_token_value and any(x is not e and str(x.get('token','')).upper()==new_token_value for x in db['exams']): return fail('Token ujian sudah digunakan.',409)
            if new_token_value: e['token']=new_token_value
        if 'duration' in d:
            try: dur=int(d['duration'])
            except: return fail('Durasi tidak valid.')
            if not 1<=dur<=600:return fail('Durasi 1-600 menit.')
            e['duration']=dur
        if 'questionIds' in d:
            owned={q['id'] for q in db['questions'] if q.get('owner')==u['id']}; ids=d['questionIds']
            if not isinstance(ids,list) or not ids or not set(ids)<=owned:return fail('Daftar soal tidak valid.')
            e['questionIds']=ids
        if 'status' in d:
            if d['status'] not in ('Aktif','Ditutup'):return fail('Status tidak valid.')
            e['status']=d['status']
        save_db(db)
    return response(e,message='Ujian diperbarui.')
@app.delete('/api/exams/<int:eid>')
@roles('dosen')
def delete_exam(eid):
    with LOCK:
        db=load_db(); u=current_user(db); e=owned_exam(db,eid,u)
        if not e:return fail('Ujian tidak ditemukan.',404)
        if any(r.get('examId')==eid for r in db['results']):return fail('Ujian sudah memiliki hasil. Tidak dapat dihapus agar riwayat tetap utuh.',409)
        db['exams'].remove(e); save_db(db)
    return response(message='Ujian dihapus.')

@app.get('/api/payments')
@roles('keuangan','mahasiswa')
def list_payments():
    db=load_db(); u=current_user(db); rows=db['payments'] if u['role']=='keuangan' else [p for p in db['payments'] if p.get('student')==u['id']]
    return response(rows)
@app.post('/api/payments')
@roles('mahasiswa')
def create_payment():
    d=request.get_json(silent=True) or {}; eid=d.get('examId')
    with LOCK:
        db=load_db(); u=current_user(db); e=next((x for x in db['exams'] if str(x['id'])==str(eid) and x.get('status')=='Aktif'),None)
        if not e:return fail('Ujian aktif tidak ditemukan.',404)
        old=payment_for(db,u['id'],eid)
        if old and old.get('status') in ('Menunggu','LUNAS'):return fail('Pengajuan pembayaran untuk ujian ini sudah ada.',409)
        p={'id':next_id(db['payments']),'student':u['id'],'studentName':u['name'],'examId':e['id'],'amount':50000,'status':'Menunggu','date':now_text(),'note':'Simulasi','accessToken':''}; db['payments'].append(p); save_db(db)
    return response(p,201,'Pengajuan pembayaran simulasi dikirim.')
@app.patch('/api/payments/<int:pid>')
@roles('keuangan')
def process_payment(pid):
    d=request.get_json(silent=True) or {}; action=d.get('action')
    with LOCK:
        db=load_db(); p=next((x for x in db['payments'] if x['id']==pid),None)
        if not p:return fail('Pembayaran tidak ditemukan.',404)
        if p.get('status')!='Menunggu':return fail('Hanya pengajuan Menunggu yang dapat diproses.',409)
        if action=='approve':p['status']='LUNAS';p['accessToken']=token()
        elif action=='reject':p['status']='Ditolak';p['accessToken']=''
        else:return fail('Aksi tidak valid.')
        save_db(db)
    return response(p,message='Pembayaran diproses.')

@app.get('/api/admin/students')
@roles('keuangan')
def pending_students():
    db=load_db(); return response([public_user(u) for u in db['users'] if u.get('role')=='mahasiswa' and not u.get('approved',True)])
@app.patch('/api/admin/students/<sid>')
@roles('keuangan')
def process_student(sid):
    action=(request.get_json(silent=True) or {}).get('action')
    with LOCK:
        db=load_db(); u=next((x for x in db['users'] if x['id']==sid and x.get('role')=='mahasiswa'),None)
        if not u:return fail('Mahasiswa tidak ditemukan.',404)
        if action=='approve':u['approved']=True
        elif action=='reject':db['users'].remove(u)
        else:return fail('Aksi tidak valid.')
        save_db(db)
    return response(message='Permintaan pendaftaran diproses.')
@app.get('/api/admin/lecturers')
@roles('keuangan')
def lecturers():
    db=load_db(); return response([public_user(u) for u in db['users'] if u.get('role')=='dosen'])
@app.post('/api/admin/lecturers')
@roles('keuangan')
def add_lecturer():
    d=request.get_json(silent=True) or {}; uid=str(d.get('id','')).strip().upper(); name=str(d.get('name','')).strip(); username=str(d.get('username','')).strip(); password=str(d.get('password',''))
    if not all((uid,name,username,password)):return fail('Semua kolom wajib diisi.')
    if len(password)<6:return fail('Password minimal 6 karakter.')
    with LOCK:
        db=load_db()
        if any(x['id'].lower()==uid.lower() or x['username'].lower()==username.lower() for x in db['users']):return fail('ID atau username sudah digunakan.',409)
        u={'id':uid,'name':name,'username':username,'password':generate_password_hash(password),'role':'dosen'};db['users'].append(u);save_db(db)
    return response(public_user(u),201,'Akun dosen dibuat.')
@app.put('/api/admin/lecturers/<uid>')
@roles('keuangan')
def edit_lecturer(uid):
    d=request.get_json(silent=True) or {}
    with LOCK:
        db=load_db();u=next((x for x in db['users'] if x['id']==uid and x.get('role')=='dosen'),None)
        if not u:return fail('Dosen tidak ditemukan.',404)
        if 'name' in d:u['name']=str(d['name']).strip()
        if 'username' in d:
            un=str(d['username']).strip()
            if any(x is not u and x['username'].lower()==un.lower() for x in db['users']):return fail('Username sudah digunakan.',409)
            u['username']=un
        if d.get('password'):u['password']=generate_password_hash(str(d['password']))
        save_db(db)
    return response(public_user(u),message='Akun dosen diperbarui.')

@app.get('/api/results')
@roles('dosen','mahasiswa')
def list_results():
    db=load_db();u=current_user(db)
    if u['role']=='mahasiswa': rows=[r for r in db['results'] if r.get('student')==u['id']]
    else:
        eids={e['id'] for e in db['exams'] if e.get('owner')==u['id']}; rows=[r for r in db['results'] if r.get('examId') in eids]
    return response(rows)

@app.post('/api/exams/<int:eid>/start')
@roles('mahasiswa')
def start_exam(eid):
    d=request.get_json(silent=True) or {}; supplied=str(d.get('token','')).strip().upper()
    with LOCK:
        db=load_db();u=current_user(db);e=next((x for x in db['exams'] if x['id']==eid and x.get('status')=='Aktif'),None)
        if not e:return fail('Ujian tidak aktif atau tidak ditemukan.',404)
        if result_for(db,u['id'],eid):return fail('Ujian ini sudah pernah dikerjakan.',409)
        p=payment_for(db,u['id'],eid)
        if not p or p.get('status')!='LUNAS' or not p.get('accessToken'):return fail('Pembayaran harus LUNAS dan token telah diterbitkan.')
        key=f"{u['id']}_{eid}"; attempts=int(db['tokenAttempts'].get(key,0))
        if attempts>=3:return fail('Batas tiga percobaan token telah tercapai.',403)
        if not secrets.compare_digest(supplied,p['accessToken'].upper()):
            attempts+=1;db['tokenAttempts'][key]=attempts;db['tokenLog'][key]=db.get('tokenLog',{}).get(key,[])+[{'success':False,'at':now_text()}];save_db(db)
            return fail(f'Token salah. Sisa percobaan: {3-attempts}.',403)
        qs=exam_questions(db,e)
        if not qs:return fail('Paket ujian tidak memiliki soal yang valid.',409)
        active=db['activeExams'].get(key)
        if not active:
            active={'examId':eid,'startedAt':int(time.time()),'endsAt':int(time.time())+int(e['duration'])*60,'answers':{},'doubts':[]};db['activeExams'][key]=active
        db['tokenAttempts'].pop(key,None);db.setdefault('tokenLog',{}).setdefault(key,[]).append({'success':True,'at':now_text()});save_db(db)
        safe_q=[{k:q.get(k) for k in ('id','type','text','options','weight')} for q in qs]
        return response({'exam':{k:e.get(k) for k in ('id','title','duration')},'questions':safe_q,'endsAt':active['endsAt'],'answers':active.get('answers',{}),'doubts':active.get('doubts',[])},message='Ujian dimulai.')

@app.put('/api/exams/<int:eid>/answers')
@roles('mahasiswa')
def save_answers(eid):
 d=request.get_json(silent=True) or {}; answers=d.get('answers',{}); doubts=d.get('doubts',[])
 if not isinstance(answers,dict) or not isinstance(doubts,list):return fail('Format jawaban tidak valid.')
 with LOCK:
    db=load_db();u=current_user(db);key=f"{u['id']}_{eid}";active=db['activeExams'].get(key)
    if not active:return fail('Sesi ujian tidak ditemukan.',404)
    if int(time.time())>=active['endsAt']:return fail('Waktu ujian telah habis.',409)
    e=next((x for x in db['exams'] if x['id']==eid),None);qs=exam_questions(db,e) if e else []; valid={str(q['id']):q for q in qs}
    cleaned={}
    for qid,val in answers.items():
        q=valid.get(str(qid))
        if not q:continue
        val=str(val)
        if q['type']=='PG' and val not in 'ABCD'[:len(q.get('options',[]))]:val=''
        cleaned[str(q['id'])]=val[:10000]
    active['answers']=cleaned;active['doubts']=[int(x) for x in doubts if str(x).isdigit() and int(x) in [q['id'] for q in qs]];save_db(db)
 return response(message='Jawaban tersimpan.')

@app.post('/api/exams/<int:eid>/submit')
@roles('mahasiswa')
def submit_exam(eid):
 d=request.get_json(silent=True) or {}
 with LOCK:
    db=load_db();u=current_user(db);key=f"{u['id']}_{eid}";active=db['activeExams'].get(key);e=next((x for x in db['exams'] if x['id']==eid),None)
    if not active or not e:return fail('Sesi ujian tidak ditemukan.',404)
    if result_for(db,u['id'],eid):return fail('Hasil ujian sudah tercatat.',409)
    timed_out=int(time.time())>=int(active['endsAt'])
    if not timed_out and d.get('answers') is not None:
        answers=d['answers'] if isinstance(d['answers'],dict) else {};active['answers']=answers
    answers=active.get('answers',{});qs=exam_questions(db,e);reviews=[];essay=[];score=0;maxscore=0
    for q in qs:
        w=int(q.get('weight',0));maxscore+=w;v=str(answers.get(str(q['id']),'')).strip()
        if q['type']=='PG':
            correct=v==q.get('answer');points=w if correct else 0;score+=points
            correct_text=q.get('options',[])[ord(q['answer'])-65] if q.get('answer') in 'ABCD' and len(q.get('options',[]))>=ord(q['answer'])-64 else q.get('answer','')
            reviews.append({'questionId':q['id'],'question':q['text'],'answer':v,'correctAnswer':q.get('answer',''),'correct':correct,'note':'Jawaban benar.' if correct else f"Jawaban salah. Kunci: {q.get('answer','')}. {correct_text}",'points':points,'maxPoints':w,'graded':True})
        else:
            essay.append({'questionId':q['id'],'answer':v,'graded':False,'score':0});reviews.append({'questionId':q['id'],'question':q['text'],'answer':v,'correctAnswer':'Dinilai oleh dosen','correct':False,'note':'Menunggu koreksi dosen.','points':0,'maxPoints':w,'graded':False})
    r={'id':next_id(db['results']),'student':u['id'],'studentName':u['name'],'examId':eid,'examTitle':e['title'],'score':score,'maxScore':maxscore,'finalScore':None if essay else (round(score/maxscore*100) if maxscore else 0),'status':'MENUNGGU PENILAIAN' if essay else 'FINAL','essayAnswers':essay,'date':now_text(),'completedAt':now_text(),'questionReviews':reviews,'answers':answers,'questionSnapshot':[dict(q) for q in qs],'autoSubmitted':bool(timed_out)}
    db['results'].append(r);db['activeExams'].pop(key,None);db.get('answerDrafts',{}).pop(key,None);db.get('doubtDrafts',{}).pop(key,None);save_db(db)
 return response(r,message='Jawaban ujian berhasil dikirim.')

@app.patch('/api/results/<int:rid>/grade')
@roles('dosen')
def grade_result(rid):
 d=request.get_json(silent=True) or {};grades=d.get('grades',[])
 if not isinstance(grades,list):return fail('Format penilaian tidak valid.')
 with LOCK:
    db=load_db();u=current_user(db);r=next((x for x in db['results'] if x['id']==rid and not x.get('demo')),None)
    if not r:return fail('Hasil tidak ditemukan.',404)
    e=owned_exam(db,r['examId'],u)
    if not e:return fail('Hasil ini bukan milik ujian Anda.',403)
    qmap={q['id']:q for q in exam_questions(db,e)}
    for g in grades:
        q=qmap.get(g.get('questionId'))
        if not q or q['type']!='ESAI':continue
        try:points=int(g.get('points',0))
        except:return fail('Nilai esai harus angka.')
        if not 0<=points<=int(q['weight']):return fail(f"Nilai soal {q['id']} di luar bobot.")
        rev=next((x for x in r.get('questionReviews',[]) if x.get('questionId')==q['id']),None)
        if rev:rev.update(points=points,graded=True,correct=points>0,note=str(g.get('note','')).strip())
        ea=next((x for x in r.get('essayAnswers',[]) if x.get('questionId')==q['id']),None)
        if ea:ea.update(score=points,graded=True)
    r['score']=sum(int(x.get('points',0)) for x in r.get('questionReviews',[]));r['status']='FINAL' if all(x.get('graded',True) for x in r.get('questionReviews',[])) else 'MENUNGGU PENILAIAN';r['finalScore']=round(r['score']/r['maxScore']*100) if r.get('maxScore') else 0;save_db(db)
 return response(r,message='Penilaian esai tersimpan.')

@app.errorhandler(413)
def too_large(_):return fail('Ukuran data terlalu besar.',413)
@app.errorhandler(500)
def internal(_):return fail('Terjadi kesalahan internal pada server.',500)

if __name__=='__main__':
    app.run(host='127.0.0.1',port=int(os.environ.get('PORT',5000)),debug=os.environ.get('FLASK_DEBUG','0')=='1')
