#!/usr/bin/env python3
"""Collect the FASTag species pilot results of one mode into two tables.
usage: collect.py <out_dir/mode> <pilot_selection.tsv> <prefix>
writes <prefix>.per_file.tsv and <prefix>.genus_long.tsv
per file: MS2 spectra and tag rows (log), tagged spectra (distinct spectrum ids in the tag table), spectra with taxon
evidence ("units", the Species: log line), Homo count, wall time and peak RSS (/usr/bin/time -v)."""
import sys,os,re,csv
d,sel,prefix=sys.argv[1:4]
rows=list(csv.DictReader(open(sel),delimiter="\t"))
def grab(pat,txt,cast=float,default=None):
    m=re.search(pat,txt)
    return cast(m.group(1)) if m else default
def wall_seconds(t):
    m=re.search(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): (\S+)",t)
    if not m: return None
    p=[float(x) for x in m.group(1).split(":")]
    return p[0]*3600+p[1]*60+p[2] if len(p)==3 else p[0]*60+p[1]
pf=open(prefix+".per_file.tsv","w"); gl=open(prefix+".genus_long.tsv","w")
pcols=["file","stratum","bv_status","nugent","sti","ms2_spectra","tag_rows","tagged_spectra","evidence_spectra","homo_spectra",
       "nonhomo_spectra","nonhomo_share_of_evidence","nonhomo_share_of_tagged","evidence_share_of_tagged","n_rows_report","wall_s","peak_rss_mb","user_s","fastag_wall_s","fastag_peak_mb","exit"]
pf.write("\t".join(pcols)+"\n")
ghdr=None
for r in rows:
    b=r["file"][:-4]
    def rd(ext):
        p=os.path.join(d,b+ext)
        return open(p,errors="replace").read() if os.path.exists(p) else ""
    log,tm=rd(".log"),rd(".time")
    ms2=grab(r"(\d+) MS2 spectra, \d+ tags",log,int); tags=grab(r"\d+ MS2 spectra, (\d+) tags",log,int)
    units=grab(r"Species: (\d+) spectra contributed taxon evidence",log,int)
    tagged=rd(".tagged_spectra").strip(); tagged=int(tagged) if tagged else None
    homo=0; n=0
    sp=os.path.join(d,b+".species.tsv")
    if os.path.exists(sp):
        rr=list(csv.reader(open(sp),delimiter="\t"))
        if rr:
            if ghdr is None:
                ghdr=rr[0]; gl.write("file\tstratum\tbv_status\tnugent\tsti\treport_order\t"+"\t".join(ghdr)+"\n")
            for i,x in enumerate(rr[1:],1):
                n+=1
                gl.write("\t".join([r["file"],r["stratum"],r["bv_status"],r["nugent"],r["sti"],str(i)]+x)+"\n")
                if x[2]=="Homo": homo=int(x[3])
    non=units-homo if units is not None else None
    f=lambda a,b_: f"{a/b_:.4f}" if (a is not None and b_) else "NA"
    vals=[r["file"],r["stratum"],r["bv_status"],r["nugent"],r["sti"],ms2,tags,tagged,units,homo,non,f(non,units),f(non,tagged),f(units,tagged),n,
          wall_seconds(tm),
          (lambda v: None if v is None else round(v/1024,1))(grab(r"Maximum resident set size \(kbytes\): (\d+)",tm)),
          grab(r"User time \(seconds\): ([\d.]+)",tm),
          grab(r"FASTag took ([\d.]+) s \(wall\)",log), grab(r"Peak Memory Usage: (\d+) MB",log,int),
          grab(r"Exit status: (\d+)",tm,int)]
    pf.write("\t".join("NA" if v is None else str(v) for v in vals)+"\n")
pf.close(); gl.close()
