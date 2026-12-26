"""Original offline synthetic teaching simulator; NOT the deployed ERP."""
import csv, hashlib, io, json, sqlite3, unittest
HEADER=['product_id','expected_version','name','spec','unit','price_minor']
class Reject(Exception): pass
class Lab:
 def __init__(self):
  self.db=sqlite3.connect(':memory:')
  self.db.executescript('''CREATE TABLE product(tenant TEXT,sku TEXT,name TEXT,spec TEXT,unit TEXT,draft INTEGER,published INTEGER,version INTEGER,PRIMARY KEY(tenant,sku));CREATE TABLE audit(tenant TEXT,actor TEXT,action TEXT,sku TEXT,old_version INTEGER,new_version INTEGER,request TEXT);CREATE TABLE job(tenant TEXT,key TEXT,actor TEXT,hash TEXT,PRIMARY KEY(tenant,key));''')
  for t in ('fiction-A','fiction-B'):
   for sku,price in [('T01',1200),('T02',2500)]:self.db.execute('INSERT INTO product VALUES(?,?,?,?,?,?,?,?)',(t,sku,'紙製標卡','一張','件',price,price,1))
  self.db.commit()
  self.members={'a-manager':('fiction-A','manager'),'a-clerk':('fiction-A','clerk'),'b-manager':('fiction-B','manager')}
 def authorize(self,actor,t,write=False):
  v=self.members.get(actor)
  if not v or v[0]!=t or (write and v[1]!='manager'):raise Reject('denied')
 def get(self,actor,t,sku):
  self.authorize(actor,t)
  row=self.db.execute('SELECT name,spec,unit,draft,published,version FROM product WHERE tenant=? AND sku=?',(t,sku)).fetchone()
  if row is None:raise Reject('unknown')
  return row
 def update(self,actor,t,sku,version,name,spec,unit,price,key):
  self.authorize(actor,t,True)
  if type(price)!=int or not 0<=price<=1000000 or not all(isinstance(x,str) and 0<len(x)<=80 for x in (name,spec,unit)):raise Reject('invalid')
  old=self.get(actor,t,sku)
  if old[-1]!=version:raise Reject('version conflict')
  self.db.execute('UPDATE product SET name=?,spec=?,unit=?,draft=?,version=version+1 WHERE tenant=? AND sku=? AND version=?',(name,spec,unit,price,t,sku,version))
  self.db.execute('INSERT INTO audit VALUES(?,?,?,?,?,?,?)',(t,actor,'draft',sku,version,version+1,key))
 def publish(self,actor,t,sku,version):
  self.authorize(actor,t,True)
  with self.db:
   old=self.get(actor,t,sku)
   if old[-1]!=version:raise Reject('version conflict')
   self.db.execute('UPDATE product SET published=draft,version=version+1 WHERE tenant=? AND sku=? AND version=?',(t,sku,version))
   self.db.execute('INSERT INTO audit VALUES(?,?,?,?,?,?,?)',(t,actor,'publish',sku,version,version+1,'manual'))
 def batch(self,actor,t,key,raw):
  self.authorize(actor,t,True)
  if not isinstance(key,str) or not 1<=len(key)<=80 or len(raw)>8192:raise Reject('invalid')
  h=hashlib.sha256(raw.encode()).hexdigest()
  with self.db:
   old=self.db.execute('SELECT actor,hash FROM job WHERE tenant=? AND key=?',(t,key)).fetchone()
   if old:
    if old!=(actor,h):raise Reject('key mismatch')
    return 'replay'
   r=csv.reader(io.StringIO(raw));head=next(r,None)
   if head!=HEADER:raise Reject('header')
   rows=list(r)
   if not 1<=len(rows)<=20 or any(len(x)!=6 for x in rows) or len({x[0] for x in rows})!=len(rows):raise Reject('rows')
   for sku,v,name,spec,unit,p in rows:
    if not(v.isascii() and v.isdecimal() and p.isascii() and p.isdecimal()):raise Reject('numeric')
    self.update(actor,t,sku,int(v),name,spec,unit,int(p),key)
   self.db.execute('INSERT INTO job VALUES(?,?,?,?)',(t,key,actor,h))
  return 'applied'
 def audit_count(self,t):return self.db.execute('SELECT count(*) FROM audit WHERE tenant=?',(t,)).fetchone()[0]
def sample(version2=1):return ','.join(HEADER)+'\nT01,1,原創紙卡,一張,件,1300\nT02,'+str(version2)+',原創紙卡盒,一盒,盒,2600\n'
class Tests(unittest.TestCase):
 def setUp(self):self.l=Lab()
 def get(self,sku='T01'):return self.l.get('a-manager','fiction-A',sku)
 def test_draft_not_published(self):
  self.l.batch('a-manager','fiction-A','1',sample());self.assertEqual(self.get()[-3:],(1300,1200,2))
 def test_publish(self):
  self.l.batch('a-manager','fiction-A','1',sample());self.l.publish('a-manager','fiction-A','T01',2);self.assertEqual(self.get()[-3:],(1300,1300,3))
 def test_atomic_stale(self):
  with self.assertRaises(Reject):self.l.batch('a-manager','fiction-A','1',sample(99))
  self.assertEqual(self.get()[-3:],(1200,1200,1));self.assertEqual(self.l.audit_count('fiction-A'),0)
 def test_replay(self):
  self.l.batch('a-manager','fiction-A','1',sample());self.assertEqual(self.l.batch('a-manager','fiction-A','1',sample()),'replay');self.assertEqual(self.l.audit_count('fiction-A'),2)
 def test_changed_payload(self):
  self.l.batch('a-manager','fiction-A','1',sample());
  with self.assertRaises(Reject):self.l.batch('a-manager','fiction-A','1',sample().replace('1300','1400'))
 def test_empty_price(self):
  with self.assertRaises(Reject):self.l.batch('a-manager','fiction-A','1',sample().replace('1300',''))
 def test_explicit_zero(self):
  self.l.batch('a-manager','fiction-A','1',sample().replace('1300','0'));self.assertEqual(self.get()[-3:],(0,1200,2))
 def test_cross_tenant(self):
  with self.assertRaises(Reject):self.l.batch('a-manager','fiction-B','1',sample())
  self.assertEqual(self.l.get('b-manager','fiction-B','T01')[-1],1)
 def test_clerk_denied(self):
  with self.assertRaises(Reject):self.l.batch('a-clerk','fiction-A','1',sample())
  self.assertEqual(self.l.audit_count('fiction-A'),0)
 def test_revoked_replay(self):
  self.l.batch('a-manager','fiction-A','1',sample());self.l.members.pop('a-manager')
  with self.assertRaises(Reject):self.l.batch('a-manager','fiction-A','1',sample())
 def test_unknown_second(self):
  with self.assertRaises(Reject):self.l.batch('a-manager','fiction-A','1',sample().replace('T02','UNKNOWN'))
  self.assertEqual(self.get()[-1],1)
if __name__=='__main__':unittest.main(verbosity=2)
