const { branches, read, write } = require('../models/store');
module.exports = async function orders(ctx) {
  const { req,url,body,send,user }=ctx;if(!url.pathname.startsWith('/api/orders'))return false;if(!user)return send(401,{error:'Please sign in again.'});
  const d=read();
  if(req.method==='POST'&&url.pathname==='/api/orders'){if(user.role!=='customer')return send(403,{error:'Customer sign-in required.'});const b=await body();if(!branches.includes(b.branch)||!Array.isArray(b.items)||!b.items.length)return send(400,{error:'Order details are incomplete.'});const next=Math.max(1000,...d.orders.map(x=>Number(String(x.id).replace(/\D/g,''))||0))+1;const o={id:'FB'+next,branch:b.branch,items:b.items.map(x=>`${String(x.name||'Product')} x${Math.max(1,Number(x.quantity)||1)}`).join(', '),total:Math.max(0,Math.round(Number(b.total)||0)),status:'New',deliveryApproval:'Not requested',customerEmail:user.email,createdAt:new Date().toISOString()};d.orders.push(o);write(d);return send(201,{ok:true,id:o.id});}
  const m=url.pathname.match(/^\/api\/orders\/([^/]+)\/(status|approve)$/);if(m&&req.method==='POST'){const o=d.orders.find(x=>x.id===m[1]);if(!o||(user.role==='staff'&&o.branch!==user.branch)||user.role==='customer')return send(404,{error:'Order not found for your account.'});if(m[2]==='approve'){o.status='Delivered';o.deliveryApproval='Approved'}else{const b=await body();o.status=String(b.status||o.status)}write(d);return send(200,{ok:true});}
  return send(404,{error:'Not found.'});
};
