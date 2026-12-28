/* CBT-AI V3 — localStorage data layer. This is a local demo, not a secure server. */
(() => {
  'use strict';
  const DB_KEY = 'cbt_ai_v3_database';
  const SESSION_KEY = 'cbt_ai_v3_session';
  const clone = value => value == null ? value : JSON.parse(JSON.stringify(value));
  const nowText = () => new Date().toLocaleString('id-ID', {day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'});
  const nextId = rows => Math.max(0, ...rows.map(x => Number(x.id)||0)) + 1;
  const makeToken = () => 'CBT-' + Array.from(crypto.getRandomValues(new Uint8Array(5)), n => 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'[n % 32]).join('');
  const readDB = () => {
    let db;
    try { db = JSON.parse(localStorage.getItem(DB_KEY) || 'null'); } catch { db = null; }
    if (!db) {
      db = clone(window.CBT_AI_SEED || {});
      for (const k of ['users','questions','exams','payments','results','registrationRequests']) db[k] ||= [];
      for (const k of ['tokenAttempts','activeExams','tokenLog']) db[k] ||= {};
      localStorage.setItem(DB_KEY, JSON.stringify(db));
    }
    return db;
  };
  const writeDB = db => localStorage.setItem(DB_KEY, JSON.stringify(db));
  const currentUser = db => db.users.find(u => u.id === localStorage.getItem(SESSION_KEY)) || null;
  const publicUser = u => Object.fromEntries(['id','name','username','role','approved'].filter(k => k in u).map(k => [k,u[k]]));
  const response = (data=null, message='') => ({ok:true,data:clone(data),message});
  const fail = (message, status=400) => { const e = new Error(message); e.status=status; throw e; };
  const requireUser = (db, roles=[]) => { const u=currentUser(db); if(!u) fail('Silakan login terlebih dahulu.',401); if(roles.length && !roles.includes(u.role)) fail('Anda tidak memiliki izin untuk tindakan ini.',403); return u; };
  const ownedExam = (db,id,u) => db.exams.find(e=>String(e.id)===String(id)&&e.owner===u.id);
  const examQuestions = (db,e) => db.questions.filter(q=>e.questionIds.includes(q.id)&&q.owner===e.owner);
  const paymentFor = (db,student,eid) => [...db.payments].reverse().find(p=>p.student===student&&String(p.examId)===String(eid));
  const resultFor = (db,student,eid) => db.results.find(r=>r.student===student&&String(r.examId)===String(eid)&&!r.demo);
  const parseBody = opts => { try { return typeof opts.body==='string' ? JSON.parse(opts.body) : (opts.body||{}); } catch { return {}; } };
  const route = (method, path, body) => {
    const db=readDB(); let u, m;
    if(path==='/api/register' && method==='POST') {
      const sid=String(body.id||'').trim().toUpperCase(), name=String(body.name||'').trim(), username=String(body.username||'').trim(), password=String(body.password||'');
      if(!sid||!name||!username||!password) fail('ID, nama, username, dan password wajib diisi.');
      if(password.length<6) fail('Password minimal 6 karakter.');
      if(db.users.some(x=>x.id.toLowerCase()===sid.toLowerCase()||x.username.toLowerCase()===username.toLowerCase())) fail('ID atau username sudah digunakan.',409);
      db.users.push({id:sid,name,username,password,role:'mahasiswa',approved:false}); writeDB(db); return response(null,'Pendaftaran berhasil dikirim. Tunggu persetujuan Admin Keuangan.');
    }
    if(path==='/api/login' && method==='POST') {
      const username=String(body.username||'').trim(), password=String(body.password||''), role=body.role;
      u=db.users.find(x=>x.username.toLowerCase()===username.toLowerCase()&&x.role===role);
      if(!u||u.password!==password) fail('Username, password, atau peran tidak sesuai.',401);
      if(role==='mahasiswa'&&!u.approved) fail('Akun belum disetujui Admin Keuangan.',403);
      localStorage.setItem(SESSION_KEY,u.id); return response(publicUser(u),'Login berhasil.');
    }
    if(path==='/api/logout' && method==='POST') { localStorage.removeItem(SESSION_KEY); return response(null,'Logout berhasil.'); }
    if(path==='/api/me' && method==='GET') { u=requireUser(db); return response(publicUser(u)); }
    if(path==='/api/dashboard' && method==='GET') {
      u=requireUser(db); let data={};
      if(u.role==='dosen') { const es=db.exams.filter(e=>e.owner===u.id), qs=db.questions.filter(q=>q.owner===u.id), rs=db.results.filter(r=>es.some(e=>e.id===r.examId)); data={questions:qs.length,exams:es.length,activeExams:es.filter(e=>e.status==='Aktif').length,results:rs.length,pendingEssays:rs.filter(r=>['MENUNGGU PENILAIAN','Perlu diperiksa'].includes(r.status)&&!r.demo).length}; }
      else if(u.role==='mahasiswa') { const ps=db.payments.filter(p=>p.student===u.id), rs=db.results.filter(r=>r.student===u.id); data={activeExams:db.exams.filter(e=>e.status==='Aktif').length,payments:ps.length,pendingPayments:ps.filter(p=>p.status==='Menunggu').length,results:rs.length}; }
      else { const ps=db.payments; data={pendingStudents:db.users.filter(x=>x.role==='mahasiswa'&&!x.approved).length,pendingPayments:ps.filter(p=>p.status==='Menunggu').length,paidPayments:ps.filter(p=>p.status==='LUNAS').length,rejectedPayments:ps.filter(p=>p.status==='Ditolak').length,lecturers:db.users.filter(x=>x.role==='dosen').length}; }
      return response(data);
    }
    if(path==='/api/questions' && method==='GET') { u=requireUser(db,['dosen']); return response(db.questions.filter(q=>q.owner===u.id)); }
    if(path==='/api/questions' && method==='POST') {
      u=requireUser(db,['dosen']); const type=body.type||'PG', text=String(body.text||'').trim(), options=body.options||[], answer=String(body.answer||'').toUpperCase(), weight=Number(body.weight);
      if(!text||!['PG','ESAI'].includes(type)) fail('Jenis dan teks soal tidak valid.');
      if(!Number.isInteger(weight)||weight<0||weight>10000) fail('Bobot harus 0 sampai 10000.');
      if(type==='PG'&&(!Array.isArray(options)||options.length<2||options.length>4||!('ABCD'.slice(0,options.length)).includes(answer))) fail('Soal PG memerlukan minimal dua opsi dan kunci jawaban valid.');
      const q={id:nextId(db.questions),owner:u.id,type,text,options:type==='PG'?options:[],answer:type==='PG'?answer:'',weight}; db.questions.push(q); writeDB(db); return response(q,'Soal berhasil ditambahkan.');
    }
    if((m=path.match(/^\/api\/questions\/(\d+)$/))) {
      u=requireUser(db,['dosen']); const id=+m[1], q=db.questions.find(x=>x.id===id&&x.owner===u.id); if(!q) fail('Soal tidak ditemukan.',404);
      if(method==='DELETE') { if(db.exams.some(e=>e.questionIds.includes(id))) fail('Soal masih digunakan ujian. Hapus dari paket ujian terlebih dahulu.',409); db.questions=db.questions.filter(x=>x!==q); writeDB(db); return response(null,'Soal dihapus.'); }
      if(method==='PUT') { const type=body.type||q.type, text=String(body.text??q.text).trim(), options=body.options??q.options, answer=String(body.answer??q.answer).toUpperCase(), weight=Number(body.weight??q.weight); if(!['PG','ESAI'].includes(type)||!text||!Number.isInteger(weight)||weight<0) fail('Data soal tidak valid.'); if(type==='PG'&&(!Array.isArray(options)||options.length<2||options.length>4||!('ABCD'.slice(0,options.length)).includes(answer))) fail('Opsi atau kunci jawaban tidak valid.'); Object.assign(q,{type,text,weight,options:type==='PG'?options:[],answer:type==='PG'?answer:''}); writeDB(db); return response(q,'Soal diperbarui.'); }
    }
    if(path==='/api/exams' && method==='GET') { u=requireUser(db); let rows=u.role==='dosen'?db.exams.filter(e=>e.owner===u.id):u.role==='mahasiswa'?db.exams.filter(e=>e.status==='Aktif'):db.exams; return response(rows.map(e=>{const x={...e};if(u.role!=='dosen')delete x.token;return x;})); }
    if(path==='/api/exams' && method==='POST') {
      u=requireUser(db,['dosen']); const title=String(body.title||'').trim(), ids=body.questionIds, duration=Number(body.duration); if(!title||!Array.isArray(ids)||!ids.length||!Number.isInteger(duration)||duration<1||duration>600) fail('Judul, soal, dan durasi 1-600 menit wajib valid.'); const owned=new Set(db.questions.filter(q=>q.owner===u.id).map(q=>q.id)); if(ids.some(id=>!owned.has(Number(id)))) fail('Semua soal harus milik dosen yang sedang login.',403); const examToken=String(body.token||'').trim().toUpperCase()||makeToken(); if(db.exams.some(e=>e.token===examToken)) fail('Token ujian sudah digunakan.',409); const e={id:nextId(db.exams),owner:u.id,title,token:examToken,duration,status:'Aktif',questionIds:ids.map(Number)};db.exams.push(e);writeDB(db);return response(e,'Ujian dibuat.');
    }
    if((m=path.match(/^\/api\/exams\/(\d+)$/))) {
      u=requireUser(db,['dosen']); const id=+m[1], e=ownedExam(db,id,u); if(!e) fail('Ujian tidak ditemukan.',404);
      if(method==='DELETE'){if(db.results.some(r=>r.examId===id))fail('Ujian sudah memiliki hasil. Tidak dapat dihapus agar riwayat tetap utuh.',409);db.exams=db.exams.filter(x=>x!==e);writeDB(db);return response(null,'Ujian dihapus.');}
      if(method==='PUT') { if('title'in body)e.title=String(body.title).trim(); if('token'in body&&String(body.token).trim()){const t=String(body.token).trim().toUpperCase();if(db.exams.some(x=>x!==e&&x.token===t))fail('Token ujian sudah digunakan.',409);e.token=t;} if('duration'in body){const n=Number(body.duration);if(!Number.isInteger(n)||n<1||n>600)fail('Durasi 1-600 menit.');e.duration=n;} if('questionIds'in body){const ids=body.questionIds,owned=new Set(db.questions.filter(q=>q.owner===u.id).map(q=>q.id));if(!Array.isArray(ids)||!ids.length||ids.some(x=>!owned.has(Number(x))))fail('Daftar soal tidak valid.');e.questionIds=ids.map(Number);} if('status'in body){if(!['Aktif','Ditutup'].includes(body.status))fail('Status tidak valid.');e.status=body.status;} writeDB(db);return response(e,'Ujian diperbarui.'); }
    }
    if(path==='/api/payments'&&method==='GET'){u=requireUser(db,['keuangan','mahasiswa']);return response(u.role==='keuangan'?db.payments:db.payments.filter(p=>p.student===u.id));}
    if(path==='/api/payments'&&method==='POST'){u=requireUser(db,['mahasiswa']);const e=db.exams.find(x=>String(x.id)===String(body.examId)&&x.status==='Aktif');if(!e)fail('Ujian aktif tidak ditemukan.',404);const old=paymentFor(db,u.id,body.examId);if(old&&['Menunggu','LUNAS'].includes(old.status))fail('Pengajuan pembayaran untuk ujian ini sudah ada.',409);const p={id:nextId(db.payments),student:u.id,studentName:u.name,examId:e.id,amount:50000,status:'Menunggu',date:nowText(),note:'Simulasi',accessToken:''};db.payments.push(p);writeDB(db);return response(p,'Pengajuan pembayaran simulasi dikirim.');}
    if((m=path.match(/^\/api\/payments\/(\d+)$/))&&method==='PATCH'){u=requireUser(db,['keuangan']);const p=db.payments.find(x=>x.id===+m[1]);if(!p)fail('Pembayaran tidak ditemukan.',404);if(p.status!=='Menunggu')fail('Hanya pengajuan Menunggu yang dapat diproses.',409);if(body.action==='approve'){p.status='LUNAS';p.accessToken=makeToken();}else if(body.action==='reject'){p.status='Ditolak';p.accessToken='';}else fail('Aksi tidak valid.');writeDB(db);return response(p,'Pembayaran diproses.');}
    if(path==='/api/admin/students'&&method==='GET'){u=requireUser(db,['keuangan']);return response(db.users.filter(x=>x.role==='mahasiswa'&&!x.approved).map(publicUser));}
    if((m=path.match(/^\/api\/admin\/students\/(.+)$/))&&method==='PATCH'){u=requireUser(db,['keuangan']);const sid=decodeURIComponent(m[1]),student=db.users.find(x=>x.id===sid&&x.role==='mahasiswa');if(!student)fail('Mahasiswa tidak ditemukan.',404);if(body.action==='approve')student.approved=true;else if(body.action==='reject')db.users=db.users.filter(x=>x!==student);else fail('Aksi tidak valid.');writeDB(db);return response(null,'Permintaan pendaftaran diproses.');}
    if(path==='/api/admin/lecturers'&&method==='GET'){u=requireUser(db,['keuangan']);return response(db.users.filter(x=>x.role==='dosen').map(publicUser));}
    if(path==='/api/admin/lecturers'&&method==='POST'){u=requireUser(db,['keuangan']);const id=String(body.id||'').trim().toUpperCase(),name=String(body.name||'').trim(),username=String(body.username||'').trim(),password=String(body.password||'');if(!id||!name||!username||!password)fail('Semua kolom wajib diisi.');if(password.length<6)fail('Password minimal 6 karakter.');if(db.users.some(x=>x.id.toLowerCase()===id.toLowerCase()||x.username.toLowerCase()===username.toLowerCase()))fail('ID atau username sudah digunakan.',409);const nu={id,name,username,password,role:'dosen'};db.users.push(nu);writeDB(db);return response(publicUser(nu),'Akun dosen dibuat.');}
    if((m=path.match(/^\/api\/admin\/lecturers\/(.+)$/))&&method==='PUT'){u=requireUser(db,['keuangan']);const l=db.users.find(x=>x.id===decodeURIComponent(m[1])&&x.role==='dosen');if(!l)fail('Dosen tidak ditemukan.',404);if('name'in body)l.name=String(body.name).trim();if('username'in body){const un=String(body.username).trim();if(db.users.some(x=>x!==l&&x.username.toLowerCase()===un.toLowerCase()))fail('Username sudah digunakan.',409);l.username=un;}if(body.password)l.password=String(body.password);writeDB(db);return response(publicUser(l),'Akun dosen diperbarui.');}
    if(path==='/api/results'&&method==='GET'){u=requireUser(db,['dosen','mahasiswa']);if(u.role==='mahasiswa')return response(db.results.filter(r=>r.student===u.id));const eids=new Set(db.exams.filter(e=>e.owner===u.id).map(e=>e.id));return response(db.results.filter(r=>eids.has(r.examId)));}
    if((m=path.match(/^\/api\/exams\/(\d+)\/start$/))&&method==='POST'){
      u=requireUser(db,['mahasiswa']);const id=+m[1],e=db.exams.find(x=>x.id===id&&x.status==='Aktif');if(!e)fail('Ujian tidak aktif atau tidak ditemukan.',404);if(resultFor(db,u.id,id))fail('Ujian ini sudah pernah dikerjakan.',409);const p=paymentFor(db,u.id,id);if(!p||p.status!=='LUNAS'||!p.accessToken)fail('Pembayaran harus LUNAS dan token telah diterbitkan.');const key=`${u.id}_${id}`,attempts=Number(db.tokenAttempts[key]||0);if(attempts>=3)fail('Batas tiga percobaan token telah tercapai.',403);if(String(body.token||'').trim().toUpperCase()!==p.accessToken.toUpperCase()){db.tokenAttempts[key]=attempts+1;db.tokenLog[key]=[...(db.tokenLog[key]||[]),{success:false,at:nowText()}];writeDB(db);fail(`Token salah. Sisa percobaan: ${2-attempts}.`,403);}const qs=examQuestions(db,e);if(!qs.length)fail('Paket ujian tidak memiliki soal yang valid.',409);let active=db.activeExams[key];if(!active){const startedAt=Math.floor(Date.now()/1000);active={examId:id,startedAt,endsAt:startedAt+e.duration*60,answers:{},doubts:[]};db.activeExams[key]=active;}db.tokenAttempts[key]=0;db.tokenLog[key]=[...(db.tokenLog[key]||[]),{success:true,at:nowText()}];writeDB(db);return response({exam:{id:e.id,title:e.title,duration:e.duration},questions:qs.map(q=>({id:q.id,type:q.type,text:q.text,options:q.options,weight:q.weight})),endsAt:active.endsAt,answers:active.answers||{},doubts:active.doubts||[]},'Ujian dimulai.');
    }
    if((m=path.match(/^\/api\/exams\/(\d+)\/answers$/))&&method==='PUT') {u=requireUser(db,['mahasiswa']);const id=+m[1],key=`${u.id}_${id}`,active=db.activeExams[key];if(!active)fail('Sesi ujian tidak ditemukan.',404);if(Math.floor(Date.now()/1000)>=active.endsAt)fail('Waktu ujian telah habis.',409);if(!body.answers||typeof body.answers!=='object'||!Array.isArray(body.doubts))fail('Format jawaban tidak valid.');const e=db.exams.find(x=>x.id===id),qs=e?examQuestions(db,e):[],valid=new Map(qs.map(q=>[String(q.id),q])),clean={};for(const [qid,val0] of Object.entries(body.answers)){const q=valid.get(String(qid));if(!q)continue;let val=String(val0);if(q.type==='PG'&&!('ABCD'.slice(0,q.options.length)).includes(val))val='';clean[String(q.id)]=val.slice(0,10000);}active.answers=clean;active.doubts=body.doubts.map(Number).filter(x=>qs.some(q=>q.id===x));writeDB(db);return response(null,'Jawaban tersimpan.');}
    if((m=path.match(/^\/api\/exams\/(\d+)\/submit$/))&&method==='POST'){
      u=requireUser(db,['mahasiswa']);const id=+m[1],key=`${u.id}_${id}`,active=db.activeExams[key],e=db.exams.find(x=>x.id===id);if(!active||!e)fail('Sesi ujian tidak ditemukan.',404);if(resultFor(db,u.id,id))fail('Hasil ujian sudah tercatat.',409);const timedOut=Math.floor(Date.now()/1000)>=active.endsAt;if(!timedOut&&body.answers&&typeof body.answers==='object')active.answers=body.answers;const answers=active.answers||{},qs=examQuestions(db,e),reviews=[];let score=0,maxScore=0;for(const q of qs){const w=Number(q.weight)||0;maxScore+=w;const val=String(answers[q.id]??answers[String(q.id)]??'').trim();if(q.type==='PG'){const correct=val===q.answer,points=correct?w:0;score+=points;const correctText=q.options?.['ABCD'.indexOf(q.answer)]||q.answer;reviews.push({questionId:q.id,question:q.text,answer:val,correctAnswer:q.answer,correct,note:correct?'Jawaban benar.':`Jawaban salah. Kunci: ${q.answer}. ${correctText}`,points,maxPoints:w,graded:true});}else reviews.push({questionId:q.id,question:q.text,answer:val,correctAnswer:'Dinilai oleh dosen',correct:false,note:'Menunggu koreksi dosen.',points:0,maxPoints:w,graded:false});}const hasEssay=reviews.some(x=>!x.graded),stamp=nowText();const result={id:nextId(db.results),student:u.id,studentName:u.name,examId:id,examTitle:e.title,score,maxScore,finalScore:hasEssay?null:(maxScore?Math.round(score/maxScore*100):0),status:hasEssay?'MENUNGGU PENILAIAN':'FINAL',essayAnswers:reviews.filter(x=>!x.graded).map(x=>({questionId:x.questionId,answer:x.answer,graded:false,score:0})),date:stamp,completedAt:stamp,questionReviews:reviews,answers,questionSnapshot:clone(qs),autoSubmitted:!!(timedOut||body.autoSubmitted)};db.results.push(result);delete db.activeExams[key];writeDB(db);return response(result,'Jawaban ujian berhasil dikirim.');
    }
    if((m=path.match(/^\/api\/results\/(\d+)\/grade$/))&&method==='PATCH'){
      u=requireUser(db,['dosen']);const r=db.results.find(x=>x.id===+m[1]&&!x.demo);if(!r)fail('Hasil tidak ditemukan.',404);const e=ownedExam(db,r.examId,u);if(!e)fail('Hasil ini bukan milik ujian Anda.',403);if(!Array.isArray(body.grades))fail('Format penilaian tidak valid.');const qmap=new Map(examQuestions(db,e).map(q=>[q.id,q]));for(const g of body.grades){const q=qmap.get(Number(g.questionId));if(!q||q.type!=='ESAI')continue;const points=Number(g.points);if(!Number.isInteger(points)||points<0||points>q.weight)fail(`Nilai soal ${q.id} di luar bobot.`);const rev=r.questionReviews.find(x=>x.questionId===q.id);if(rev)Object.assign(rev,{points,graded:true,correct:points>0,note:String(g.note||'').trim()});const ea=r.essayAnswers.find(x=>x.questionId===q.id);if(ea)Object.assign(ea,{score:points,graded:true});}r.score=r.questionReviews.reduce((s,x)=>s+(Number(x.points)||0),0);r.status=r.questionReviews.every(x=>x.graded!==false)?'FINAL':'MENUNGGU PENILAIAN';r.finalScore=r.maxScore?Math.round(r.score/r.maxScore*100):0;writeDB(db);return response(r,'Penilaian esai tersimpan.');
    }
    fail(`Fungsi lokal belum tersedia: ${method} ${path}`,404);
  };
  window.CBTLocalAPI = {
    async request(url, opts={}) { const method=(opts.method||'GET').toUpperCase();const rawPath=String(url).split(/[?#]/)[0];const path=rawPath.startsWith('/api/')?rawPath:new URL(url,location.href).pathname.replace(/^\/[A-Za-z]:(?=\/)/,'');try{return route(method,path,parseBody(opts));}catch(e){return {ok:false,message:e.message||'Permintaan gagal.',status:e.status||400};} },
    exportData(){return JSON.stringify(readDB(),null,2);},
    importData(text){const data=JSON.parse(text);for(const k of ['users','questions','exams','payments','results'])if(!Array.isArray(data[k]))throw new Error(`Format cadangan tidak valid: ${k}`);writeDB(data);localStorage.removeItem(SESSION_KEY);return true;},
    reset(){localStorage.removeItem(DB_KEY);localStorage.removeItem(SESSION_KEY);readDB();}
  };
})();
