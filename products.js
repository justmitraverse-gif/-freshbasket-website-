const crypto = require('node:crypto');
const { branches, read, write } = require('../models/store');
module.exports = async function products(ctx) {
  const { req, url, body, send, user } = ctx;
  if (req.method==='GET'&&url.pathname==='/api/catalog') return send(200,{products:read().products});
  if (!url.pathname.startsWith('/api/products') && !(url.pathname==='/api/data'&&req.method==='GET')) return false;
  if (!user) return send(401,{error:'Please sign in again.'});
  const d=read();
  if (req.method==='GET'&&url.pathname==='/api/data') {
    const orders=user.role==='admin'?d.orders:d.orders.filter(o=>o.branch===user.branch);
    const items=user.role==='admin'?d.products:d.products.map(p=>({...p,stock:{[user.branch]:p.stock[user.branch]||0}}));
    const customers=d.users.filter(x=>x.role==='customer');
    return send(200,{role:user.role,branch:user.branch,branches,products:items,orders,customerCount:customers.length,customerLogins:customers.reduce((n,x)=>n+(x.loginCount||0),0),customers:user.role==='admin'?customers.map(x=>({email:x.email,name:x.name,logins:x.loginCount||0,lastLogin:x.lastLogin||'Never'})):[]});
  }
  if (req.method==='POST'&&url.pathname==='/api/upload') {
    if(user.role!=='admin')return send(403,{error:'Only admin can upload product photos.'});const b=await body();
    if(!/^data:image\/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+$/.test(String(b.data||'')))return send(400,{error:'Choose PNG, JPG, WEBP, or GIF.'});
    if(Buffer.from(b.data.split(',')[1],'base64').length>3e6)return send(400,{error:'Photo must be under 3 MB.'});return send(201,{url:b.data});
  }
  if (req.method==='POST'&&url.pathname==='/api/products') {
    if(!['admin','staff'].includes(user.role))return send(403,{error:'Staff or admin sign-in required.'});const b=await body(),name=String(b.name||'').trim(),price=Number(b.price);
    if(!name||!Number.isFinite(price)||price<0)return send(400,{error:'Enter product name and price.'});
    d.products.push({id:crypto.randomBytes(5).toString('hex'),name,price,photo:String(b.photo||''),stock:Object.fromEntries(branches.map(x=>[x,x===user.branch?0:0]))});write(d);return send(201,{ok:true});
  }
  const m=url.pathname.match(/^\/api\/products\/([^/]+)$/);if(!m)return false;
  if(req.method==='PATCH') { const b=await body(),p=d.products.find(x=>x.id===m[1]);if(!p)return send(404,{error:'Product not found.'});
    if(!['admin','staff'].includes(user.role))return send(403,{error:'Staff or admin sign-in required.'});
    if(b.name!==undefined)p.name=String(b.name).trim();if(b.price!==undefined&&Number(b.price)>=0)p.price=Number(b.price);
    if(user.role==='admin'){if(b.photo!==undefined)p.photo=String(b.photo);if(b.stock)for(const br of branches)if(b.stock[br]!==undefined)p.stock[br]=Math.max(0,Math.floor(Number(b.stock[br])||0));}
    else if(b.stock!==undefined)p.stock[user.branch]=Math.max(0,Math.floor(Number(b.stock)||0));write(d);return send(200,{ok:true}); }
  if(req.method==='DELETE'){const p=d.products.find(x=>x.id===m[1]);if(!p)return send(404,{error:'Product not found.'});if(user.role==='admin')d.products=d.products.filter(x=>x.id!==m[1]);else p.stock[user.branch]=0;write(d);return send(200,{ok:true});}
  return false;
};
