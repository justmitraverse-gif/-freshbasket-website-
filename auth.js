const crypto = require('node:crypto');
const { read, write, passwordRecord } = require('../models/store');
const eq = (a, b) => { const x=Buffer.from(String(a)), y=Buffer.from(String(b)); return x.length===y.length && crypto.timingSafeEqual(x,y); };
module.exports = async function auth(ctx) {
  const { req, url, body, send, sessions } = ctx;
  if (req.method === 'POST' && url.pathname === '/api/register') {
    const b=await body(), email=String(b.email||'').trim().toLowerCase(), name=String(b.name||'').trim(), password=String(b.password||'');
    if (!email.includes('@') || name.length<2 || password.length<8) return send(400,{error:'Enter your name, a valid email, and a password with at least 8 characters.'});
    const d=read(); if(d.users.some(x=>x.email===email)) return send(409,{error:'That email already has an account.'});
    const u={email,name,role:'customer',...passwordRecord(password),loginCount:0};d.users.push(u);write(d);
    const id=crypto.randomBytes(32).toString('hex');sessions.set(id,{role:'customer',email});
    return send(201,{role:'customer',name,email},{'Set-Cookie':`fb_session=${id}; HttpOnly; SameSite=Strict; Path=/`});
  }
  if (req.method === 'POST' && url.pathname === '/api/login') {
    const b=await body(),role=b.role,email=String(b.email||'').trim().toLowerCase(),d=read(),u=d.users.find(x=>x.email===email&&x.role===role);
    if(!u||!eq(crypto.scryptSync(String(b.password||''),u.salt,64).toString('hex'),u.hash)) return send(401,{error:'Email or password did not match.'});
    u.loginCount=(u.loginCount||0)+1;u.lastLogin=new Date().toISOString();write(d);
    const id=crypto.randomBytes(32).toString('hex');sessions.set(id,{role,email,branch:u.branch||null});
    return send(200,{role,name:u.name,email,branch:u.branch||null},{'Set-Cookie':`fb_session=${id}; HttpOnly; SameSite=Strict; Path=/`});
  }
  if (req.method === 'POST' && url.pathname === '/api/logout') { sessions.delete(ctx.token); return send(200,{ok:true},{'Set-Cookie':'fb_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0'}); }
  if (req.method === 'GET' && url.pathname === '/api/me') {
    const user=ctx.user;if(!user)return send(401,{error:'Please sign in.'});const u=read().users.find(x=>x.email===user.email);
    return send(200,{role:user.role,email:user.email,name:u?.name||'',branch:user.branch||null});
  }
  return false;
};
