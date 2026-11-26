import sys
from xml.sax.saxutils import escape as e
# Uso: python3 generar_infografia.py salida  -> genera salida.svg y salida.html
OUT = sys.argv[1] if len(sys.argv) > 1 else "lakehouse-agentes-supervisados"
W,H = 1200,2030
C = dict(bg="#F4F6F9",sf="#FFFFFF",ink="#0E1E33",mu="#566779",ln="#D6DEE8",ac="#1F5FBF",acs="#E6EEFA",
         ag="#0B7471",ags="#E3F3F2",hu="#9A6212",hus="#FBF0DC",bz="#A3693B",sv="#7D8A99",gd="#B88B1E")
o=[]
def t(x,y,s,size=14,w=400,fill=C["ink"],fam="sans",anchor="start",ls=0):
    f = "'IBM Plex Mono','DejaVu Sans Mono',monospace" if fam=="mono" else "'IBM Plex Sans','DejaVu Sans',sans-serif"
    o.append(f'<text x="{x}" y="{y}" font-family="{f}" font-size="{size}" font-weight="{w}" fill="{fill}" text-anchor="{anchor}" letter-spacing="{ls}">{e(s)}</text>')
def r(x,y,w,h,fill,stroke=None,rx=10,sw=1.2):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ''
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"{s}/>')
def arrow(d,color,sw=2):
    o.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" marker-end="url(#ah-{color[1:]})"/>')
def line(d,color,sw=2,dash=None):
    ds = f' stroke-dasharray="{dash}"' if dash else ''
    o.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{ds}/>')

r(0,0,W,H,C["bg"],rx=0)
# Encabezado
t(60,70,"LAKEHOUSE · IA GENERATIVA · SEGURIDAD · MULTINUBE",14,500,C["ac"],"mono",ls=2)
t(60,120,"Un lakehouse automatizado con agentes de IA,",38,700)
t(60,166,"supervisado por personas",38,700,C["ac"])
t(60,210,"Cada rol supervisor tiene un agente asignado: el agente recibe la tarea y la prepara;",18,400,C["mu"])
t(60,236,"la persona revisa y aprueba. Ningún agente despliega en producción ni ve secretos.",18,400,C["mu"])
lx=60
for col,lab in ((C["hu"],"Persona: asigna y aprueba"),(C["ag"],"Agente de IA: prepara el trabajo"),(C["ac"],"CI/CD: despliega")):
    r(lx,262,14,14,col,rx=3); t(lx+22,274,lab,14,500,C["ink"]); lx += 22+len(lab)*7.6+34
r(800,252,340,34,C["ink"],rx=17); o.append('<path d="M824,261 l2.6,5.4 5.9,0.8 -4.3,4.1 1,5.9 -5.2,-2.8 -5.2,2.8 1,-5.9 -4.3,-4.1 5.9,-0.8 z" fill="#F2C14E"/>')
t(842,274,"Insumo clave: diccionario de datos",14,600,"#FFFFFF")

# Flujo de datos con iconos
K=dict(s3="#3F8624",db="#4D6DB3",dbx="#E3412B",mig="#7B4FD6",bi="#D9A400",ml="#0A9C88",gr="#6B7A8C",tf="#7B42BC",py="#3572A5",git="#E5532D",aws="#E08A00")
def tile(x,y,col,s=32): r(x,y,s,s,col,rx=7)
def ic(kind,x,y,col):
    tile(x,y,col); W_="#FFFFFF"; cx_,cy_=x+16,y+16
    P=lambda d,f="none",sw=1.8: o.append(f'<path d="{d}" fill="{f}" stroke="{W_}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"/>')
    if kind=="bucket": P(f"M{x+7},{y+10} L{x+10},{y+25} Q{cx_},{y+28} {x+22},{y+25} L{x+25},{y+10}"); o.append(f'<ellipse cx="{cx_}" cy="{y+10}" rx="9" ry="3" fill="none" stroke="{W_}" stroke-width="1.8"/>')
    elif kind=="db": o.append(f'<ellipse cx="{cx_}" cy="{y+9}" rx="8" ry="3" fill="none" stroke="{W_}" stroke-width="1.8"/>'); P(f"M{x+8},{y+9} V{y+23} Q{cx_},{y+28} {x+24},{y+23} V{y+9}"); P(f"M{x+8},{y+16} Q{cx_},{y+21} {x+24},{y+16}")
    elif kind=="layers":
        for k in (0,6,12): P(f"M{x+6},{y+12+k} L{cx_},{y+7+k} L{x+26},{y+12+k} L{cx_},{y+17+k} Z" if k==0 else f"M{x+6},{y+12+k} L{cx_},{y+17+k} L{x+26},{y+12+k}")
    elif kind=="mig": P(f"M{x+6},{y+11} h8 v10 h-8 z"); P(f"M{x+18},{y+11} h8 v10 h-8 z"); P(f"M{x+12},{y+7} Q{cx_},{y+3} {x+21},{y+7}")
    elif kind=="stream":
        for k in (9,16,23): P(f"M{x+6},{y+k} q5,-4 10,0 t10,0")
    elif kind=="server": P(f"M{x+8},{y+6} h16 v20 h-16 z"); P(f"M{x+11},{y+12} h10 M{x+11},{y+17} h10 M{x+11},{y+22} h4")
    elif kind=="doc": P(f"M{x+9},{y+6} h10 l5,5 v15 h-15 z"); P(f"M{x+12},{y+16} h9 M{x+12},{y+20} h9")
    elif kind=="api": t(cx_,y+21,"{ }",13,700,W_,"mono",anchor="middle")
    elif kind=="grid":
        for a in (0,9):
            for b in (0,9): o.append(f'<rect x="{x+8+a}" y="{y+8+b}" width="7" height="7" rx="1.5" fill="{W_}"/>')
    elif kind=="table": P(f"M{x+7},{y+8} h18 v16 h-18 z M{x+7},{y+13} h18 M{x+7},{y+18.5} h18 M{x+13},{y+8} v16")
    elif kind=="flask": P(f"M{x+13},{y+6} v7 l-6,11 h18 l-6,-11 v-7 M{x+11},{y+6} h10"); P(f"M{x+10},{y+19} h12")
    elif kind=="chart":
        for a,hh_ in ((8,8),(14,13),(20,17)): o.append(f'<rect x="{x+a}" y="{y+25-hh_}" width="4.5" height="{hh_}" rx="1" fill="{W_}"/>')
    elif kind=="users": o.append(f'<circle cx="{x+12}" cy="{y+12}" r="3.5" fill="{W_}"/><circle cx="{x+21}" cy="{y+12}" r="3.5" fill="{W_}"/>'); P(f"M{x+6},{y+24} a6,5 0 0 1 12,0 M{x+15},{y+24} a6,5 0 0 1 12,0")
    elif kind=="app": P(f"M{x+7},{y+8} h18 v16 h-18 z M{x+7},{y+12} h18")
    elif kind=="txt": pass
t(60,306,"FLUJO DE DATOS",12,500,C["mu"],"mono",ls=2)
stages=[("Fuentes de datos",None,[("db","db","Relacionales","SQL / NoSQL"),("server","gr","Legacy","Mainframe, ERP"),("doc","gr","Archivos","CSV, JSON, XML"),("api","db","APIs y SaaS","REST, eventos")]),
        ("Integración",None,[("mig","mig","AWS DMS","CDC"),("layers","dbx","Lakeflow","Connect"),("stream","mig","MSK / Kinesis","Streaming")]),
        ("Bronze",C["bz"],[("bucket","s3","Amazon S3","Datos crudos"),("layers","dbx","Delta Lake","Ingesta")]),
        ("Silver",C["sv"],[("bucket","s3","Amazon S3","Estandarizado"),("layers","dbx","Databricks","Transformación")]),
        ("Gold",C["gd"],[("bucket","s3","Amazon S3","Dimensional"),("layers","dbx","SQL Warehouse","Consumo")]),
        ("Productos",None,[("grid","db","Vistas","de negocio"),("table","db","Data marts","Por dominio"),("flask","ml","MLflow","Modelos ML")]),
        ("Consumo",None,[("chart","bi","Power BI","Reportes"),("users","gr","Usuarios","De negocio"),("app","gr","Aplicaciones","Vía API")])]
sw_,st_=144,156; y0=318; hh=226
for i,(ti,band,items) in enumerate(stages):
    x=60+i*st_
    r(x,y0,sw_,hh,C["sf"],C["ln"])
    o.append(f'<path d="M{x},{y0+30} V{y0+10} a10,10 0 0 1 10,-10 h{sw_-20} a10,10 0 0 1 10,10 V{y0+30} Z" fill="{band or C["acs"]}"/>')
    t(x+12,y0+20,ti,13.5,600,"#FFFFFF" if band else C["ac"])
    for j,(k,col,a,b) in enumerate(items):
        yy=y0+42+j*45; ic(k,x+10,yy,K[col]); t(x+50,yy+14,a,12,600); t(x+50,yy+28,b,11,400,C["mu"])
    if i<6: arrow(f"M{x+sw_+1},{y0+hh/2} H{x+st_-2}",C["mu"],1.5)
cx=[60+i*st_+sw_/2 for i in range(7)]
yb=y0+hh+6
def pair(x,y,role,rsub,agent,asub):
    # persona
    o.append(f'<circle cx="{x+34}" cy="{y+36}" r="19" fill="{C["hus"]}" stroke="{C["hu"]}" stroke-width="1.5"/>')
    o.append(f'<circle cx="{x+34}" cy="{y+30}" r="5.5" fill="{C["hu"]}"/>')
    o.append(f'<path d="M{x+24},{y+46} a10,9 0 0 1 20,0 z" fill="{C["hu"]}"/>')
    t(x+64,y+33,role,16,600); t(x+64,y+52,rsub,13,400,C["mu"])
    # flechas
    arrow(f"M{x+34},{y+62} V{y+112}",C["hu"],1.8); t(x+46,y+92,"asigna la tarea",12,500,C["hu"],"mono")
    arrow(f"M{x+200},{y+114} V{y+64}",C["ag"],1.8); t(x+212,y+86,"entrega un PR",12,500,C["ag"],"mono"); t(x+212,y+101,"para aprobar",12,500,C["ag"],"mono")
    # agente
    r(x+16,y+124,36,36,C["ag"],rx=8); t(x+34,y+148,"IA",14,700,"#FFFFFF",anchor="middle")
    t(x+64,y+140,agent,16,600,C["ag"]); t(x+64,y+159,asub,13,400,C["mu"])

pairs=[("Ingeniero de datos","Aprueba cada cambio del pipeline","Agente ingeniero de datos","Ingesta, Silver / Gold y tests"),
       ("Arquitecto de datos","Aprueba el diseño y el modelo","Agente arquitecto","Linaje, impacto y modelo"),
       ("Dueño del producto de datos","Acepta el caso de uso y valida","Agente de producto","Vistas, métricas y data marts")]
yc=640
for i,p in enumerate(pairs):
    x=60+i*368; r(x,yc,344,184,C["sf"],C["ln"],rx=12); pair(x,yc+6,*p)
# Flechas hacia las capas
line(f"M232,{yc} V580 H{cx[3]}",C["hu"]); [arrow(f"M{c},580 V{yb+4}",C["hu"]) for c in (cx[1],cx[2],cx[3])]
line(f"M660,{yc} V596 H{cx[4]}",C["hu"]); arrow(f"M{cx[4]},596 V{yb+4}",C["hu"])
line(f"M968,{yc} V580",C["hu"]); line(f"M{cx[5]},580 H{cx[6]}",C["hu"]); [arrow(f"M{c},580 V{yb+4}",C["hu"]) for c in (cx[5],cx[6])]


# Herramientas del agente
t(60,876,"HERRAMIENTAS QUE USA EL AGENTE PARA IMPLEMENTAR",12,500,C["mu"],"mono",ls=2)
yh=888
r(60,yh,250,210,C["ink"],rx=12)
t(80,yh+38,"Claude Code",22,700,"#FFFFFF"); t(80,yh+64,"El agente que orquesta",13,400,"#C9D4E2")
for j,l in enumerate(["Subagentes por rol","Skills: flujos repetibles","Hooks: reglas que bloquean","MCP: conexión a herramientas"]):
    o.append(f'<circle cx="86" cy="{yh+97+j*25}" r="3" fill="#6FD3CF"/>'); t(98,yh+101+j*25,l,13,500,"#FFFFFF")
tl=[("layers","dbx","Databricks CLI","Asset Bundles: jobs y","pipelines como código","propone"),
    ("txt","tf","Terraform","AWS + Databricks;","solo genera el plan","plan"),
    ("txt","py","PySpark · SQL","Transformaciones","y modelos dimensionales","propone"),
    ("layers","dbx","Unity Catalog","Linaje, etiquetas y","metadatos (vía MCP)","lee"),
    ("txt","git","Git + PR","Su única vía de","escritura, auditada","propone"),
    ("txt","aws","AWS MCP","Documentación y","precios oficiales","lee"),
    ("check","ml","Pruebas","pytest + expectativas","de calidad de datos","propone"),
    ("txt","gr","CloudWatch","Logs y métricas para","diagnosticar fallos","lee")]
glyph={"tf":"TF","py":"Py","git":"⑂","aws":"aws","gr":"≡"}
for i,(k,col,a,b,c,perm) in enumerate(tl):
    x=326+(i%4)*206; y=yh+(i//4)*110
    r(x,y,194,100,C["sf"],C["ln"])
    if k=="check":
        tile(x+12,y+12,K[col]); o.append(f'<path d="M{x+19},{y+28} l6,6 l12,-13" fill="none" stroke="#FFFFFF" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>')
    elif col=="git":
        tile(x+12,y+12,K[col]); o.append(f'<circle cx="{x+22}" cy="{y+20}" r="2.6" fill="#FFF"/><circle cx="{x+22}" cy="{y+36}" r="2.6" fill="#FFF"/><circle cx="{x+34}" cy="{y+24}" r="2.6" fill="#FFF"/><path d="M{x+22},{y+20} V{y+36} M{x+34},{y+24} q0,7 -12,9" fill="none" stroke="#FFF" stroke-width="1.8"/>')
    elif k=="txt":
        tile(x+12,y+12,K[col]); t(x+28,y+33,glyph[col],12 if col!="aws" else 11,700,"#FFFFFF","mono",anchor="middle")
    else: ic(k,x+12,y+12,K[col])
    t(x+54,y+33,a,13.5,600)
    pc={"lee":C["ag"],"propone":C["ac"],"plan":C["hu"]}[perm]
    t(x+182,y+20,perm.upper(),9.5,600,pc,"mono",anchor="end",ls=1)
    t(x+12,y+68,b,12,400,C["mu"]); t(x+12,y+85,c,12,400,C["mu"])

# Transversales
t(60,1148,"CONTROLES TRANSVERSALES · APLICAN A TODAS LAS CAPAS",12,500,C["mu"],"mono",ls=2)

trans=[("Gobierno de datos","Unity Catalog · linaje · máscaras","Data steward","Aprueba clasificación y accesos","Agente de gobierno","Etiquetas PII, dueños y máscaras"),
       ("Seguridad","IAM · KMS · Secrets Manager · logs","Seguridad de la información","Aprueba permisos y cifrado","Agente de seguridad","Revisa IAM, secretos y costos"),
       ("Despliegue continuo","Repos · CI/CD · Bundles · Jobs","DevOps / Plataforma","Aprueba el paso a producción","Agente de operación","Monitorea y propone correcciones")]
yt=1162
for i,(ti,comp,*p) in enumerate(trans):
    x=60+i*368; r(x,yt,344,246,C["acs"],C["ac"],rx=12,sw=1)
    t(x+16,yt+30,ti,18,700,C["ac"]); t(x+16,yt+52,comp,12,400,C["mu"],"mono")
    r(x+8,yt+66,328,172,C["sf"],rx=9); pair(x,yt+68,*p)

# Ciclo
t(60,1454,"CICLO DE CADA CAMBIO",12,500,C["mu"],"mono",ls=2)
steps=[("PERSONA","Asigna la tarea","al agente","hu"),("AGENTE","Prepara en un","sandbox seguro","ag"),
       ("AGENTES","Revisa gobierno","y seguridad","ag"),("PERSONA · APRUEBA","Aprueba el","Pull Request","hu"),
       ("CI/CD","Despliega a QA","y ejecuta tests","ac"),("PERSONA · APRUEBA","Autoriza el paso","a producción","hu")]
ys=1466
for i,(who,a,b,k) in enumerate(steps):
    x=60+i*183; r(x,ys,163,92,C[k+"s"],C[k],rx=9)
    t(x+12,ys+22,who,10.5,600,C[k],"mono",ls=1); t(x+12,ys+50,a,14,600); t(x+12,ys+70,b,14,600)
    if i<5: arrow(f"M{x+165},{ys+46} H{x+180}",C["mu"],1.6)
t(600,1586,"DEV: trabajan los agentes   →   QA: despliega el pipeline   →   PRODUCCIÓN: solo con aprobación humana",12.5,500,C["ink"],"mono",anchor="middle")

# Aprobación según riesgo
t(60,1630,"APROBACIÓN SEGÚN EL RIESGO",12,500,C["mu"],"mono",ls=2)
rk=[("#3F8624","Bajo","Docs, comentarios, tests nuevos","1 aprobación"),
    ("#B88B1E","Medio","Lógica Silver / Gold sin PII","1 + validación QA"),
    ("#B4232C","Alto","PII, permisos, infra, producción","2 + Seguridad")]
for i,(col,lab,d,ap) in enumerate(rk):
    y=1644+i*40; r(60,y,530,34,C["sf"],C["ln"],rx=7); r(60,y,6,34,col,rx=2)
    t(80,y+22,lab,14,700,col); t(140,y+22,d,13,400,C["ink"]); t(578,y+22,ap,12,600,C["mu"],"mono",anchor="end")
# Mejora continua
t(610,1630,"MEJORA CONTINUA",12,500,C["mu"],"mono",ls=2)
mc=[(610,1644,"Medir","DORA + métricas del agente"),(895,1644,"Aprender","Incidentes y rechazos"),
    (895,1704,"Ajustar","CLAUDE.md y reglas del agente"),(610,1704,"Evaluar","Tareas de referencia")]
for x,y,ti,d in mc:
    r(x,y,245,50,C["ags"],C["ag"],rx=8); t(x+14,y+21,ti,14,700,C["ag"]); t(x+14,y+40,d,12,400,C["mu"])
arrow("M857,1669 H893",C["ag"]); arrow("M1017,1696 V1702",C["ag"]); arrow("M893,1729 H857",C["ag"]); arrow("M732,1702 V1696",C["ag"])

# Principios
t(60,1806,"PRINCIPIOS DE SEGURIDAD",12,500,C["mu"],"mono",ls=2)
pr=[("Nunca ve secretos","Los usa por nombre; el","entorno los resuelve."),
    ("Identidad limitada","Sus credenciales no","pueden desplegar en PROD."),
    ("Solo propone","Escribe un PR; nunca","aprueba su propio cambio."),
    ("Escaneos en cada PR","Secretos, dependencias,","IaC y código inseguro."),
    ("El modelo en tu nube","Claude vía Bedrock","con endpoint privado.")]
for i,(a_,b_,c_) in enumerate(pr):
    x=60+i*219; r(x,1818,204,100,C["sf"],C["ln"]); r(x,1818,5,100,C["ag"],rx=2)
    t(x+18,1846,a_,15,600); t(x+18,1872,b_,12.5,400,C["mu"]); t(x+18,1891,c_,12.5,400,C["mu"])

line("M60,1962 H1140",C["ln"],1)
t(60,1994,"Referencia implementada en AWS · aplicable a Azure y Google Cloud",13,500,C["mu"])
t(1140,1994,"La IA prepara, las personas deciden.",13,600,C["ac"],anchor="end")

markers="".join(f'<marker id="ah-{c[1:]}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>' for c in {C["hu"],C["ag"],C["mu"],C["ac"]})
svg=(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
     f'<defs><style>@import url("https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&amp;family=IBM+Plex+Mono:wght@400;500;600&amp;display=swap");</style>{markers}</defs>'
     + "".join(o) + '</svg>')
open(OUT+".svg","w",encoding="utf-8").write(svg)
open(OUT+".html","w",encoding="utf-8").write('<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap"><style>html,body{margin:0}</style>'+svg)
