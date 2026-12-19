const auth = require('./auth');
const products = require('./products');
const orders = require('./orders');
module.exports = async function routeApi(ctx) {
  const p=ctx.url.pathname;
  if(['/api/register','/api/login','/api/logout','/api/me'].includes(p)) { await auth(ctx); return true; }
  if(p==='/api/catalog'||p==='/api/data'||p==='/api/upload'||p==='/api/products'||p.startsWith('/api/products/')) { await products(ctx); return true; }
  if(p==='/api/orders'||p.startsWith('/api/orders/')) { await orders(ctx); return true; }
  return false;
};
