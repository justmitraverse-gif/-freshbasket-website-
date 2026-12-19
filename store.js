const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const file = path.join(__dirname, '..', 'data', 'store.json');
const branches = ['Central Market', 'Lakeside', 'Station Road'];
const adminEmail = (process.env.FB_ADMIN_EMAIL || 'admin@freshbasket.local').toLowerCase();
const staffEmail = (process.env.FB_STAFF_EMAIL || 'staff@freshbasket.local').toLowerCase();
const adminPassword = process.env.FB_ADMIN_PASSWORD || 'ChangeMeAdmin123!';
const staffPassword = process.env.FB_STAFF_PASSWORD || 'FreshBasketStaff123!';
function passwordRecord(password) {
  const salt = crypto.randomBytes(16).toString('hex');
  return { salt, hash: crypto.scryptSync(password, salt, 64).toString('hex') };
}
function initialData() {
  return {
    users: [
      { email: adminEmail, name: 'Administrator', role: 'admin', ...passwordRecord(adminPassword), loginCount: 0 },
      { email: staffEmail, name: 'Central Market Staff', role: 'staff', branch: 'Central Market', ...passwordRecord(staffPassword), loginCount: 0 }
    ],
    products: [
      { id: 'milk', name: 'Fresh milk', price: 28, photo: '', stock: { 'Central Market': 18, Lakeside: 9, 'Station Road': 12 } },
      { id: 'eggs', name: 'Eggs', price: 84, photo: '', stock: { 'Central Market': 20, Lakeside: 14, 'Station Road': 8 } },
      { id: 'atta', name: 'Whole wheat atta', price: 245, photo: '', stock: { 'Central Market': 12, Lakeside: 7, 'Station Road': 15 } },
      { id: 'tomato', name: 'Tomatoes', price: 40, photo: '', stock: { 'Central Market': 16, Lakeside: 22, 'Station Road': 9 } }
    ],
    orders: [
      { id: 'FB1001', branch: 'Central Market', items: 'Milk, eggs, atta', total: 415, status: 'New', deliveryApproval: 'Not requested' },
      { id: 'FB1002', branch: 'Lakeside', items: 'Tomatoes, milk', total: 168, status: 'Out for delivery', deliveryApproval: 'Waiting' },
      { id: 'FB1003', branch: 'Station Road', items: 'Eggs, atta', total: 329, status: 'Delivered', deliveryApproval: 'Approved' }
    ]
  };
}
function read() {
  if (!fs.existsSync(file)) fs.writeFileSync(file, JSON.stringify(initialData(), null, 2));
  return JSON.parse(fs.readFileSync(file, 'utf8'));
}
function write(data) { fs.writeFileSync(file, JSON.stringify(data, null, 2)); }
module.exports = { branches, read, write, passwordRecord };
