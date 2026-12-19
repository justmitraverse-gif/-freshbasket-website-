#!/usr/bin/env python3
"""FreshBasket local website server. Start with: python3 run.py"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / 'data' / 'store.json'
BRANCHES = ['Central Market', 'Lakeside', 'Station Road']
ADMIN_EMAIL = os.environ.get('FB_ADMIN_EMAIL', 'admin@freshbasket.local').lower()
ADMIN_PASSWORD = os.environ.get('FB_ADMIN_PASSWORD', 'ChangeMeAdmin123!')
STAFF_EMAIL = os.environ.get('FB_STAFF_EMAIL', 'staff@freshbasket.local').lower()
STAFF_PASSWORD = os.environ.get('FB_STAFF_PASSWORD', 'FreshBasketStaff123!')
LAKESIDE_EMAIL = os.environ.get('FB_LAKESIDE_STAFF_EMAIL', 'lakeside@freshbasket.local').lower()
LAKESIDE_PASSWORD = os.environ.get('FB_LAKESIDE_STAFF_PASSWORD', 'LakesideStaff123!')
STATION_EMAIL = os.environ.get('FB_STATION_STAFF_EMAIL', 'stationroad@freshbasket.local').lower()
STATION_PASSWORD = os.environ.get('FB_STATION_STAFF_PASSWORD', 'StationRoadStaff123!')
SESSIONS = {}


def password_record(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 180000).hex()
    return {'salt': salt, 'hash': digest}


def initial_data():
    return {
        'users': [
            {'email': ADMIN_EMAIL, 'name': 'Administrator', 'role': 'admin', **password_record(ADMIN_PASSWORD), 'loginCount': 0},
            {'email': STAFF_EMAIL, 'name': 'Central Market Staff', 'role': 'staff', 'branch': 'Central Market', **password_record(STAFF_PASSWORD), 'loginCount': 0},
            {'email': LAKESIDE_EMAIL, 'name': 'Lakeside Staff', 'role': 'staff', 'branch': 'Lakeside', **password_record(LAKESIDE_PASSWORD), 'loginCount': 0},
            {'email': STATION_EMAIL, 'name': 'Station Road Staff', 'role': 'staff', 'branch': 'Station Road', **password_record(STATION_PASSWORD), 'loginCount': 0},
        ],
        'products': json.loads((ROOT / 'data' / 'catalog_seed.json').read_text()),
        'orders': [
            {'id':'FB1001','branch':'Central Market','items':'Milk, eggs, atta','total':415,'status':'New','deliveryApproval':'Not requested'},
            {'id':'FB1002','branch':'Lakeside','items':'Tomatoes, milk','total':168,'status':'Out for delivery','deliveryApproval':'Waiting'},
            {'id':'FB1003','branch':'Station Road','items':'Eggs, atta','total':329,'status':'Delivered','deliveryApproval':'Approved'},
        ],
    }


def read_data():
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        DATA_FILE.write_text(json.dumps(initial_data(), indent=2))
    data=json.loads(DATA_FILE.read_text())
    # Preserve saved edits while adding products or branch users introduced in newer versions.
    known={x['email'] for x in data.get('users',[])}
    for email,name,branch,password in [(STAFF_EMAIL,'Central Market Staff','Central Market',STAFF_PASSWORD),(LAKESIDE_EMAIL,'Lakeside Staff','Lakeside',LAKESIDE_PASSWORD),(STATION_EMAIL,'Station Road Staff','Station Road',STATION_PASSWORD)]:
        if email not in known:data.setdefault('users',[]).append({'email':email,'name':name,'role':'staff','branch':branch,**password_record(password),'loginCount':0})
    catalog=json.loads((ROOT/'data'/'catalog_seed.json').read_text())
    product_ids={x['id'] for x in data.get('products',[])}
    data.setdefault('products',[]).extend(x for x in catalog if x['id'] not in product_ids)
    write_data(data)
    return data


def write_data(data):
    DATA_FILE.write_text(json.dumps(data, indent=2))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print('%s - %s' % (self.address_string(), fmt % args))

    def send_json(self, status, data, headers=None):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(payload)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(payload)

    def get_body(self):
        length = int(self.headers.get('Content-Length', '0'))
        if length > 6_000_000:
            raise ValueError('Request is too large.')
        raw = self.rfile.read(length)
        return json.loads(raw) if raw else {}

    def session_cookie_name(self, role=None, branch=None):
        role = role or self.headers.get('X-Portal-Role', '')
        branch = branch if branch is not None else self.headers.get('X-Portal-Branch', '')
        suffix = ''
        if role == 'staff':
            suffix = '_' + re.sub(r'[^a-z0-9]+', '_', str(branch).lower()).strip('_')
        return f'fb_{role}{suffix}_session' if role else 'fb_session'

    def current_user(self):
        role = self.headers.get('X-Portal-Role', '')
        branch = self.headers.get('X-Portal-Branch', '')
        cookie = SimpleCookie()
        cookie.load(self.headers.get('Cookie', ''))
        morsel = cookie.get(self.session_cookie_name(role, branch))
        return SESSIONS.get(morsel.value) if morsel else None

    def cookie_header(self, token, role, branch=None, clear=False):
        age = '; Max-Age=0' if clear else ''
        name = self.session_cookie_name(role, branch)
        return {'Set-Cookie': f'{name}={token}; HttpOnly; SameSite=Strict; Path=/{age}'}

    def do_GET(self):
        path = urlparse(self.path).path
        user = self.current_user()
        if path == '/api/catalog':
            return self.send_json(200, {'products': read_data()['products']})
        if path == '/api/me':
            if not user:
                return self.send_json(401, {'error':'Please sign in.'})
            account = next((x for x in read_data()['users'] if x['email'] == user['email']), {})
            return self.send_json(200, {'role':user['role'],'email':user['email'],'name':account.get('name',''),'branch':user.get('branch')})
        if path == '/api/customer/orders':
            if not user or user['role'] != 'customer': return self.send_json(401, {'error':'Please sign in as a customer.'})
            saved=[o for o in read_data()['orders'] if o.get('customerEmail')==user['email']]
            steps={'New':0,'Being prepared':1,'Ready for pickup':2,'Picked up':3,'Out for delivery':4,'Delivered':5}
            orders=[]
            for o in saved:
                items=o.get('items',[]); items=items if isinstance(items,list) else []
                orders.append({'id':o['id'],'branch':o['branch'],'items':[{'pid':i.get('pid',''),'q':i.get('quantity',1),'unit':i.get('unit',0)} for i in items],'itemsTotal':o['total'],'fee':0,'total':o['total'],'step':steps.get(o.get('status'),0),'deliveryApproval':o.get('deliveryApproval'),'address':o.get('address',''),'slot':o.get('slot',''),'instr':o.get('instr',''),'bike':1 if o.get('status')=='Delivered' else 0,'sub':None,'rating':0,'when':o.get('createdAt',''),'seed':False})
            return self.send_json(200, {'orders':orders})
        if path == '/api/data':
            if not user:
                return self.send_json(401, {'error':'Please sign in again.'})
            data = read_data()
            orders = data['orders'] if user['role'] == 'admin' else [x for x in data['orders'] if x['branch'] == user.get('branch')]
            orders=[{**o,'itemsText':o.get('items') if isinstance(o.get('items'),str) else ', '.join(f"{i.get('name','Product')} x{i.get('quantity',1)}" for i in o.get('items',[]))} for o in orders]
            products = data['products'] if user['role'] == 'admin' else [{**x,'stock':{user['branch']:x['stock'].get(user['branch'],0)}} for x in data['products']]
            customers = [x for x in data['users'] if x['role'] == 'customer']
            return self.send_json(200, {'role':user['role'],'branch':user.get('branch'),'branches':BRANCHES,'products':products,'orders':orders,'customerCount':len(customers),'customerLogins':sum(x.get('loginCount',0) for x in customers),'customers':[{'name':x['name'],'email':x['email'],'logins':x.get('loginCount',0),'lastLogin':x.get('lastLogin','Never')} for x in customers] if user['role']=='admin' else []})
        pages = {'/':'customer.html','/customer.html':'customer.html','/staff':'staff.html','/staff.html':'staff.html','/staff-central-market.html':'staff-central-market.html','/staff-lakeside.html':'staff-lakeside.html','/staff-station-road.html':'staff-station-road.html','/admin':'admin.html','/admin.html':'admin.html'}
        if path in pages:
            return self.send_file(ROOT/'views'/pages[path])
        if path in ['/app.js','/style.css']:
            return self.send_file(ROOT/'public'/path.lstrip('/'))
        return self.send_json(404, {'error':'Page not found.'})

    def send_file(self, filename):
        if not filename.is_file():
            return self.send_json(404, {'error':'File not found.'})
        content = filename.read_bytes()
        kind = 'text/html; charset=utf-8' if filename.suffix == '.html' else 'text/javascript; charset=utf-8' if filename.suffix == '.js' else 'text/css; charset=utf-8'
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            body = self.get_body()
            data = read_data()
            if path == '/api/register':
                email=str(body.get('email','')).strip().lower(); name=str(body.get('name','')).strip(); password=str(body.get('password',''))
                if '@' not in email or len(name)<2 or len(password)<8:
                    return self.send_json(400, {'error':'Enter your name, valid email, and password with at least 8 characters.'})
                if any(x['email']==email for x in data['users']):
                    return self.send_json(409, {'error':'That email already has an account.'})
                data['users'].append({'email':email,'name':name,'role':'customer',**password_record(password),'loginCount':0});write_data(data)
                token=secrets.token_hex(32);SESSIONS[token]={'role':'customer','email':email}
                return self.send_json(201, {'role':'customer','name':name,'email':email}, self.cookie_header(token, 'customer'))
            if path == '/api/login':
                role=body.get('role');email=str(body.get('email','')).strip().lower();account=next((x for x in data['users'] if x['email']==email and x['role']==role),None)
                if account and role=='staff' and body.get('branch') and account.get('branch')!=body.get('branch'):account=None
                if not account:
                    return self.send_json(401, {'error':'Email or password did not match.'})
                digest=hashlib.pbkdf2_hmac('sha256',str(body.get('password','')).encode(),account['salt'].encode(),180000).hex()
                if not hmac.compare_digest(digest,account['hash']):
                    return self.send_json(401, {'error':'Email or password did not match.'})
                account['loginCount']=account.get('loginCount',0)+1;account['lastLogin']=time.strftime('%Y-%m-%d %H:%M:%S');write_data(data)
                token=secrets.token_hex(32);SESSIONS[token]={'role':role,'email':email,'branch':account.get('branch')}
                return self.send_json(200, {'role':role,'name':account['name'],'email':email,'branch':account.get('branch')}, self.cookie_header(token, role, account.get('branch')))
            if path == '/api/logout':
                user=self.current_user()
                for key,value in list(SESSIONS.items()):
                    if value is user:SESSIONS.pop(key,None)
                return self.send_json(200, {'ok':True}, self.cookie_header('',user['role'],user.get('branch'),True))
            user=self.current_user()
            if not user:
                return self.send_json(401, {'error':'Please sign in again.'})
            if path == '/api/upload':
                if user['role']!='admin':return self.send_json(403, {'error':'Only admin can upload photos.'})
                image=str(body.get('data',''))
                if not re.match(r'^data:image/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+$',image):return self.send_json(400, {'error':'Choose PNG, JPG, WEBP, or GIF.'})
                if len(base64.b64decode(image.split(',',1)[1]))>3_000_000:return self.send_json(400, {'error':'Photo must be under 3 MB.'})
                return self.send_json(201, {'url':image})
            if path == '/api/products':
                if user['role'] not in ('admin','staff'):return self.send_json(403, {'error':'Staff or admin sign-in required.'})
                name=str(body.get('name','')).strip();price=float(body.get('price',-1))
                if not name or price<0:return self.send_json(400, {'error':'Enter product name and price.'})
                stock={b:0 for b in BRANCHES};data['products'].append({'id':secrets.token_hex(5),'name':name,'price':price,'photo':str(body.get('photo','')),'stock':stock});write_data(data)
                return self.send_json(201, {'ok':True})
            if path == '/api/orders':
                if user['role']!='customer':return self.send_json(403, {'error':'Customer sign-in required.'})
                branch=body.get('branch');items=body.get('items')
                if branch not in BRANCHES or not isinstance(items,list) or not items:return self.send_json(400, {'error':'Order details are incomplete.'})
                next_id=max([1000]+[int(re.sub(r'\D','',o['id']) or 0) for o in data['orders']])+1
                order={'id':'FB'+str(next_id),'branch':branch,'items':[{'pid':str(x.get('pid','')),'name':str(x.get('name','Product')),'quantity':max(1,int(x.get('quantity',1))),'unit':max(0,round(float(x.get('unit',0))))} for x in items],'total':max(0,round(float(body.get('total',0)))),'status':'New','deliveryApproval':'Not requested','customerEmail':user['email'],'address':str(body.get('address','')),'slot':str(body.get('slot','')),'instr':str(body.get('instr','')),'createdAt':time.strftime('%Y-%m-%d %H:%M:%S')}
                data['orders'].append(order);write_data(data);return self.send_json(201, {'ok':True,'id':order['id']})
            match=re.fullmatch(r'/api/orders/([^/]+)/(status|approve)',path)
            if match:
                order=next((x for x in data['orders'] if x['id']==match.group(1)),None)
                if not order or user['role']=='customer' or (user['role']=='staff' and order['branch']!=user.get('branch')):return self.send_json(404, {'error':'Order not found for this account.'})
                if match.group(2)=='approve':order['status']='Delivered';order['deliveryApproval']='Approved'
                else:order['status']=str(body.get('status',order['status']))
                write_data(data);return self.send_json(200, {'ok':True})
            return self.send_json(404, {'error':'API route not found.'})
        except Exception as error:
            return self.send_json(400, {'error':str(error)})

    def do_PATCH(self):
        path=urlparse(self.path).path;user=self.current_user()
        if not user:return self.send_json(401, {'error':'Please sign in again.'})
        match=re.fullmatch(r'/api/products/([^/]+)',path)
        if not match:return self.send_json(404, {'error':'API route not found.'})
        try:
            body=self.get_body();data=read_data();product=next((x for x in data['products'] if x['id']==match.group(1)),None)
            if not product:return self.send_json(404, {'error':'Product not found.'})
            if user['role'] not in ('admin','staff'):return self.send_json(403, {'error':'Staff or admin sign-in required.'})
            if 'name' in body:product['name']=str(body['name']).strip()
            if 'price' in body and float(body['price'])>=0:product['price']=float(body['price'])
            if user['role']=='admin':
                if 'photo' in body:product['photo']=str(body['photo'])
                for branch,value in body.get('stock',{}).items():
                    if branch in BRANCHES:product['stock'][branch]=max(0,int(value))
            elif 'stock' in body:product['stock'][user['branch']]=max(0,int(body['stock']))
            write_data(data);return self.send_json(200, {'ok':True})
        except Exception as error:return self.send_json(400, {'error':str(error)})

    def do_DELETE(self):
        path=urlparse(self.path).path;user=self.current_user();match=re.fullmatch(r'/api/products/([^/]+)',path)
        if not user:return self.send_json(401, {'error':'Please sign in again.'})
        if not match:return self.send_json(404, {'error':'API route not found.'})
        data=read_data();product=next((x for x in data['products'] if x['id']==match.group(1)),None)
        if not product:return self.send_json(404, {'error':'Product not found.'})
        if user['role']=='admin':data['products']=[x for x in data['products'] if x['id']!=match.group(1)]
        elif user['role']=='staff':product['stock'][user['branch']]=0
        else:return self.send_json(403, {'error':'Staff or admin sign-in required.'})
        write_data(data);return self.send_json(200, {'ok':True})

if __name__=='__main__':
    read_data()
    print('FreshBasket is running at http://localhost:3000')
    print('Customer: http://localhost:3000/customer.html')
    print('Central Market staff: http://localhost:3000/staff-central-market.html')
    print('Lakeside staff: http://localhost:3000/staff-lakeside.html')
    print('Station Road staff: http://localhost:3000/staff-station-road.html')
    print('Admin: http://localhost:3000/admin.html')
    ThreadingHTTPServer(('127.0.0.1',3000),Handler).serve_forever()
