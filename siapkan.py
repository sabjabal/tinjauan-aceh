import json,os,re,sys,shutil
c=json.load(open('konfigurasi.json',encoding='utf8'))
repo=os.environ.get('GITHUB_REPOSITORY','akun/repo'); br=os.environ.get('GITHUB_REF_NAME','main')
uji=c.get('modeUji',True)
app,ban=('ca-app-pub-3940256099942544~3347511713','ca-app-pub-3940256099942544/6300978111') if uji else (c['admobAppId'],c['bannerId'])
if not uji and ('~' not in app or '/' not in ban or '3940256099942544' in app+ban): sys.exit('ID AdMob di konfigurasi.json belum benar')
if not uji and '@' not in c['email']: sys.exit('Isi email di konfigurasi.json')
def edit(p,a,b):
    s=open(p,encoding='utf8').read(); s,n=re.subn(a,lambda _:b,s,count=1)
    if not n: sys.exit(f'Gagal mengubah {p}: {a}')
    open(p,'w',encoding='utf8').write(s)
def web():
    os.makedirs('www',exist_ok=True); p='www/index.html'; shutil.copy('index.html',p); owner,name=repo.split('/')
    edit(p,r"const DATA_URL=''",f"const DATA_URL='https://raw.githubusercontent.com/{repo}/{br}/data.json'")
    edit(p,r"const WEB_URL=''",f"const WEB_URL='https://{owner.lower()}.github.io/{name}/privacy.html'")
    edit(p,r"const AD_ID='[^']*', TEST=\w+",f"const AD_ID='{ban}', TEST={'true' if uji else 'false'}")
    if '@' in c['email']: edit(p,r'\[EMAIL REDAKSI\]',c['email'])
def android():
    m='android/app/src/main/'; x=m+'AndroidManifest.xml'
    edit(x,'</application>',f'<meta-data android:name="com.google.android.gms.ads.APPLICATION_ID" android:value="{app}"/></application>')
    s=open(x).read().replace('@mipmap/ic_launcher_round','@drawable/ic_app').replace('@mipmap/ic_launcher','@drawable/ic_app'); open(x,'w').write(s)
    r=m+'res/'
    for d in ('drawable','drawable-anydpi-v26'): os.makedirs(r+d,exist_ok=True)
    shutil.copy('ic_app.png',r+'drawable/ic_app.png'); shutil.copy('ic_app.png',r+'drawable/ic_fg.png')
    open(r+'drawable-anydpi-v26/ic_app.xml','w').write('<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android"><background android:drawable="@android:color/black"/><foreground><inset android:drawable="@drawable/ic_fg" android:inset="12%"/></foreground></adaptive-icon>')
    edit('android/app/build.gradle',r'versionCode \d+',f"versionCode {os.environ.get('GITHUB_RUN_NUMBER','1')}")
web() if sys.argv[1]=='web' else android()
