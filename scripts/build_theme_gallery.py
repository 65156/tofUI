"""Build theme-gallery-example.html: dummy reports in every theme, one page."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

R = str(Path(__file__).resolve().parent.parent) + os.sep
workdir = tempfile.TemporaryDirectory()
os.chdir(workdir.name)

outs={"alb_dns_name":{"sensitive":False},"cluster_endpoint":{"sensitive":False,"value":"new.cluster.local"},"db_password":{"sensitive":True,"value":"x"},"subnet_ids":{"sensitive":False,"value":["subnet-0a1","subnet-0b2"]}}
d=json.load(open(R+'has-changes-example.json')); d['planned_values']={'outputs':outs}; json.dump(d,open('plan.json','w'))
json.dump({'planned_values':{'outputs':{k:v for k,v in outs.items() if 'value' in v}}},open('none.json','w'))
def W(name, text):
    Path(name).write_text(text, encoding='utf-8')

W('none.txt','No changes. Your infrastructure matches the configuration.\n')
W('err.txt',open(R+'has-errors-example.log').read())
ops='''aws_s3_bucket.assets: Creating...
aws_s3_bucket.assets: Creation complete after 3s [id=acme-assets]
aws_instance.web: Modifying... [id=i-0abc]
aws_instance.web: Modifications complete after 12s [id=i-0abc]
aws_sqs_queue.legacy: Destroying... [id=legacy]
aws_sqs_queue.legacy: Destruction complete after 1s
'''
W('ok.txt',ops+'''
Apply complete! Resources: 1 added, 1 changed, 1 destroyed.

Outputs:

bucket = "acme-assets"
db_password = <sensitive>
subnet_ids = [
  "subnet-0a1",
  "subnet-0b2",
]
''')
W('fail.txt',ops+'''aws_db_instance.main: Creating...

╷
│ Error: creating RDS DB Instance (main): DBSubnetGroupNotFoundFault: DB subnet group 'acme-db' does not exist
│
│   with aws_db_instance.main,
│   on db.tf line 12, in resource "aws_db_instance" "main":
│   12: resource "aws_db_instance" "main" {
│
╵
''')
states=[("Changes",["plan.json","--stdout-tf-log",R+"has-changes-example.log"],None),
("No changes",["none.json","--terraform-exit-code","0","--stdout-tf-log","none.txt"],None),
("Plan error",["--terraform-exit-code","1"],"err.txt"),
("Apply",["--apply-mode","--terraform-exit-code","0","--stdout-tf-log","ok.txt"],None),
("Apply failed",["--apply-mode","--terraform-exit-code","1","--stdout-tf-log","fail.txt"],None)]
themes=["colorful-light","colorful-dark","maze-light","maze-dark","light"]
docs={}
for s,a,i in states:
    for t in themes:
        n=(s+'-'+t).replace(' ','-').lower()
        subprocess.run([sys.executable,'-m','tofui',*a,'--build-name',n,'--display-name','acme-prod / networking','--theme',t,'--embed-log','--build-url','https://example.com/build/42'],stdin=open(i or os.devnull),check=True,stdout=subprocess.DEVNULL,env={**os.environ,'PYTHONPATH':R})
        docs[s+'|'+t]=Path(n+'.html').read_text(encoding='utf-8')
data=json.dumps(docs).replace('</','<\\/')
W(R+'theme-gallery-example.html','''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>tofUI theme gallery</title><style>
body{margin:0;height:100vh;display:flex;flex-direction:column;font:14px system-ui;background:#1f2328;color:#fff}
nav{display:flex;flex-wrap:wrap;gap:6px 20px;padding:10px 14px}nav div{display:flex;flex-wrap:wrap;gap:6px}
button{font:inherit;padding:5px 11px;border:1px solid #57606a;border-radius:6px;background:transparent;color:#fff;cursor:pointer}
button[aria-pressed=true]{background:#fff;color:#1f2328}iframe{flex:1;border:0;background:#fff}</style>
<nav><div id="s"></div><div id="t"></div></nav><iframe id="f" title="Report"></iframe><script>
const D='''+data+''',cur={s:"Changes",t:"colorful-light"};
function row(k,names){const el=document.getElementById(k);names.forEach(n=>{const b=document.createElement("button");b.textContent=n;b.onclick=()=>{cur[k]=n;show()};el.append(b)})}
function show(){for(const k of["s","t"])for(const b of document.getElementById(k).children)b.setAttribute("aria-pressed",b.textContent===cur[k]);document.getElementById("f").srcdoc=D[cur.s+"|"+cur.t]}
row("s",'''+json.dumps([s[0] for s in states])+''');row("t",'''+json.dumps(themes)+''');show();
</script></html>''')
os.chdir(R)
workdir.cleanup()
