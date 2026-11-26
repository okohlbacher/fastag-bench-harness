import sys, zipfile, re, xml.etree.ElementTree as ET
ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
z=zipfile.ZipFile(sys.argv[1]); out=sys.argv[2]
ss=[]
if 'xl/sharedStrings.xml' in z.namelist():
    for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si',ns):
        ss.append(''.join(t.text or '' for t in si.iter('{%s}t'%ns['m'])))
wb=ET.fromstring(z.read('xl/workbook.xml'))
names=[s.get('name') for s in wb.find('m:sheets',ns)]
sheets=sorted([n for n in z.namelist() if re.match(r'xl/worksheets/sheet\d+\.xml',n)],key=lambda x:int(re.findall(r'\d+',x)[0]))
def col(r):
    c=re.match(r'[A-Z]+',r).group(); n=0
    for ch in c: n=n*26+ord(ch)-64
    return n-1
for name,sh in zip(names,sheets):
    rows=[]
    for row in ET.fromstring(z.read(sh)).iter('{%s}row'%ns['m']):
        vals={}
        for c in row.findall('m:c',ns):
            v=c.find('m:v',ns); t=c.get('t')
            if t=='inlineStr':
                val=''.join(x.text or '' for x in c.iter('{%s}t'%ns['m']))
            elif v is None: continue
            else: val=ss[int(v.text)] if t=='s' else v.text
            vals[col(c.get('r'))]=val
        if vals: rows.append([vals.get(i,'') for i in range(max(vals)+1)])
    fn='%s.%s.tsv'%(out,re.sub(r'\W','_',name))
    with open(fn,'w') as f:
        for r in rows: f.write('\t'.join(x.replace('\t',' ').replace('\n',' ') for x in r)+'\n')
    print(fn,len(rows))
