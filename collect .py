from concurrent.futures import ThreadPoolExecutor
import csv,os,html,json,re,sys,time,datetime as dt,urllib.request,urllib.parse,xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
WIB=dt.timezone(dt.timedelta(hours=7))
FEEDS=['https://aceh.antaranews.com/rss/terkini.xml']  # tambahkan RSS media lain di sini
GDELT='https://api.gdeltproject.org/api/v2/doc/doc?query=aceh%20sourcecountry:ID&mode=artlist&format=json&maxrecords=250&timespan=2d&sort=datedesc'
WIL='Aceh Barat Daya,Aceh Barat,Aceh Besar,Aceh Jaya,Aceh Selatan,Aceh Singkil,Aceh Tamiang,Aceh Tenggara,Aceh Tengah,Aceh Timur,Aceh Utara,Banda Aceh,Bener Meriah,Bireuen,Gayo Lues,Langsa,Lhokseumawe,Nagan Raya,Pidie Jaya,Pidie,Sabang,Simeulue,Subulussalam'.split(',')
KAT=[('Bencana','banjir|longsor|gempa|tsunami|kebakaran|bencana|pengungsi'),('Keamanan & HAM','tembak|bentrok|komnas ham|kekerasan|konflik lahan'),
('Hukum','sengketa|gugat|praperadilan|tipikor|kpk|korupsi|tersangka|polisi|polda|jaksa|kejari|pengadilan|sidang|narkoba|sabu|ditangkap|vonis'),('Ekonomi','ekonomi|inflasi|harga|umkm|investasi|bank|pasar|petani|nelayan'),
('Pendidikan','sekolah|siswa|guru|kampus|mahasiswa|universitas'),('Kesehatan','kesehatan|rumah sakit|rsud|dokter|penyakit|stunting'),
('Lingkungan','gajah|harimau|hutan|tambang|sampah|lingkungan'),('Infrastruktur','jalan|jembatan|listrik|bandara|pelabuhan|irigasi'),
('Budaya','budaya|adat|festival|seni|sejarah|wisata'),('Politik',r'dpra|dprk|\bdpr\b|partai|pilkada|otsus|uupa|\bgam\b|bendera|gubernur|bupati|wali kota'),('Sosial','bantuan|miskin|sosial|warga')]
KAT=[(k,re.sub(r'(?<=[|])(seni|adat|jalan|bank|pasar|sabu|sosial)(?![a-z])',r'\\b\1\\b',p).replace('harga',r'\bharga')) for k,p in KAT]
STOP=set('aceh yang untuk dengan akan dari pada dalam warga kabupaten kota pemerintah provinsi hari jadi oleh saat usai tahun banda timur utara barat selatan tengah'.split())
TAMBAH={'Politik':r'\b(?:ppp|pkb|pks|golkar|gerindra|nasdem|demokrat|kip|dprd|bupati|wagub|sekda)\b','Hukum':r'polres|polsek|curanmor|pencuri|judi|khalwat','Infrastruktur':r'pembangunan|huntara|hunian|drainase|pdam','Pendidikan':r'pelajar|santri|dayah|beasiswa','Sosial':r'zakat|baitul mal|yatim|santuni|donasi','Budaya':r'zikir|maulid|ramadhan'}
KAT=[(k,p+'|'+TAMBAH[k] if k in TAMBAH else p) for k,p in KAT]+[('Olahraga',r'olahraga|atlet|sepak ?bola|persiraja|turnamen|porprov|\bpora\b')]
BUANG=STOP|set(' '.join(WIL).lower().split())|set('raya jaya gelar minta siap warga aceh bupati wali gubernur pemkab pemko polres masyarakat korban dua tiga ini itu dan'.split())
def pola(a):
    p=re.escape(a)
    if a.startswith(('gubernur','bupati','wali kota')): p=r'(?<!wakil )'+p
    if a.endswith('aceh barat'): p+=r'(?! daya)'
    if a.endswith('pidie'): p+=r'(?! jaya)'
    return p
def muat_tokoh():
    t=json.load(open('tokoh.json',encoding='utf8'))
    if os.path.exists('tokoh_partai.csv'):
        for r in csv.DictReader(open('tokoh_partai.csv',encoding='utf-8-sig')):
            nama=(r.get('nama') or '').strip()
            if not nama: continue
            alias=[x.strip().lower() for x in (r.get('nama_panggilan') or '').split(';') if x.strip()]
            if ' ' in nama: alias.append(nama.lower())
            alias.append('%s %s %s'%(r['jabatan'].lower(),r['partai'].lower(),nama.lower()))
            t.setdefault('%s (%s %s %s)'%(nama,r['jabatan'],r['partai'],r['wilayah']),[]).extend(alias)
    return t
TOKOH=[(n,re.compile(r'\b(?:'+'|'.join(map(pola,v))+r')\b')) for n,v in muat_tokoh().items()]
def kunci(t): return {w for w in re.findall('[a-z0-9]+',t.lower()) if (len(w)>2 or w.isdigit() and len(w)>1) and w not in BUANG}
def kelompokkan(auto):
    # Bandingkan hanya dengan judul pertama kelompok agar topik tidak melebar.
    idx={}; grup=[]
    for e in sorted(auto,key=lambda e:e.get('ts',e['tgl'])):
        low=e['ket'].lower(); a=kunci(low); hari=dt.date.fromisoformat(e['tgl']); best=None; skor=0
        for i in sorted({i for w in a for i in idx.get(w,())}):
            g=grup[i]; n=len(a&g['k']); s=n/len(a|g['k'])
            if (hari-g['h']).days<=7 and (g['wil']==e['wil'] or 'Seluruh Aceh' in (g['wil'],e['wil'])) and (n>=3 and s>=.34 or n>=2 and s>=.5) and s>skor: best,skor=g,s
        if best is None:
            best=dict(k=a,h=hari,wil=e['wil'],isu=e['ket'],kat=next((k for k,r in KAT if re.search(r,low)),'Lainnya'))
            for w in a: idx.setdefault(w,[]).append(len(grup))
            grup.append(best)
        e['isu']=best['isu']; e['kat']=best['kat']; e.pop('tokoh',None)
        t=[n for n,r in TOKOH if r.search(low)]
        if t: e['tokoh']=t
    return auto
def get(u):
    for i in range(2):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'TinjauanID/1.0'}),timeout=12).read()
        except Exception as e: err=e; time.sleep(2)
    raise err
def gdelt():
    for a in json.loads(get(GDELT),strict=False).get('articles',[]):
        yield a['title'],a['url'],a['domain'],dt.datetime.strptime(a['seendate'],'%Y%m%dT%H%M%SZ').replace(tzinfo=dt.timezone.utc),''
def rss(u):
    for i in ET.fromstring(get(u)).iter('item'):
        try: d=parsedate_to_datetime(i.findtext('pubDate'))
        except Exception: continue
        yield i.findtext('title',''),i.findtext('link',''),urllib.parse.urlparse(u).netloc,d if d.tzinfo else d.replace(tzinfo=WIB),clean(i.findtext('description'))
LOKAL='portalnusa.com portalsatu.com atjehwatch.com dialeksis.com beritanusa.com habakini.com beritamerdeka.net popularitas.com rmolaceh.id masakini.co komparatif.id krusial.com sudutberita.id apjn.net acehstandar.com theacehpost.com acehnews.id orinews.id seputaraceh.com harie.id peunawa.com sinarpidie.co jbnn.net acehsiber.com relasinasional.com tinjauan.id wartanad.id mediananggroe.com kontrasaceh.net radarnews.co.id acehinspirasi.com acehekspres.com suaraaceh.net kabartamiang.com koranaceh.net gurubaru.com indojayanews.com meuseuraya.id kanalinspirasi.com portalssi.com agaranews.com gananews.com lintasgayo.com koalisi.co mediaaceh.co lensapost.net catat.co serambinews.com ajnn.net'.split()  # ATS Aceh Desember 2026
def lokal(d):
    try:
        x=list(rss('https://%s/feed/'%d))
        if x: return x
    except Exception: pass
    return list(gnews(q('site:'+d)))
def q(s): return 'https://news.google.com/rss/search?'+urllib.parse.urlencode({'q':s+' when:30d','hl':'id','gl':'ID','ceid':'ID:id'})
QUERIES=[q('"%s" Aceh'%w) for w in WIL]+[q(s) for s in ('Aceh trending','Aceh dugaan korupsi','Aceh sengketa hukum','Aceh gugatan pengadilan')]
def clean(s): return ' '.join(html.unescape(re.sub('<[^>]+>',' ',s or '')).split())[:220]
def gnews(u):
    for i in ET.fromstring(get(u)).iter('item'):
        s=i.find('source'); t=i.findtext('title','')
        if s is None: continue
        yield t.rsplit(' - ',1)[0],i.findtext('link',''),urllib.parse.urlparse(s.get('url')).netloc,parsedate_to_datetime(i.findtext('pubDate')),''
def og(u):
    try:
        h=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'TinjauanID/1.0'}),timeout=10).read(200000).decode('utf8','ignore')
        m=re.search(r'<meta[^>]+(?:og:description|name="description")[^>]+content="([^"]+)',h)
        return clean(m[1]) if m else ''
    except Exception: return ''
def media(d):
    p=d.split('.'); n=3 if len(p)>2 and p[-1]=='id' and p[-2] in ('co','or','go','ac','web','my') else 2
    return '.'.join(p[-n:])
def tok(t): return set(re.findall('[a-z0-9]{4,}',t.lower()))-STOP
def main():
    data=json.load(open('data.json',encoding='utf8'))
    seen={e['url'] for e in data if e.get('media')}; titles={(e['media'],e['ket']) for e in data if e.get('media')}
    items=[]; ok=0
    jobs=[('GDELT',gdelt)]+[(u,lambda u=u:rss(u)) for u in FEEDS]+[(d,lambda d=d:lokal(d)) for d in LOKAL]+[(u,lambda u=u:gnews(u)) for u in QUERIES]
    def run(j):
        try: got=list(j[1]()); print(j[0],len(got)); return got
        except Exception as e: print(j[0],'GAGAL',e)
    with ThreadPoolExecutor(8) as ex:
        for got in ex.map(run,jobs):
            if got is not None: items+=got; ok+=1
    if not ok: sys.exit('Semua sumber gagal')
    area=r'\b(?:aceh|'+'|'.join(w.lower() for w in WIL)+r')\b'
    n=0
    for title,url,dom,t,desc in sorted(items,key=lambda x:x[3]):
        title=re.sub(r'\s+([,.:;?!%])',r'\1',' '.join(title.split())); low=title.lower(); m=media(dom)
        if low.startswith('tag:') or not url.startswith('http') or url in seen or (m,title) in titles or (m not in LOKAL and not re.search(area,low)): continue
        day=t.astimezone(WIB).date(); wil=next((w for w in WIL if re.search(r'\b'+w.lower()+r'\b',low)),'Seluruh Aceh')
        if not desc and 'news.google' not in url and n<80: desc=og(url); n+=1
        data.append(dict(ring_isi=desc,ts=t.astimezone(WIB).isoformat(),isu=title,kat='Lainnya',tgl=str(day),skor=25,ket=title,url=url,media=m,wil=wil))
        seen.add(url); titles.add((m,title))
    auto=kelompokkan(sorted((e for e in data if e.get('media')),key=lambda e:e['tgl'])[-12000:])
    json.dump([e for e in data if not e.get('media')]+auto,open('data.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
    print('total',len(data))
if __name__=='__main__': main()
