"""build_inputs_ext.py — ΙΔΙΑ λογικη με build_inputs.py αλλα περιλαμβανει και τα νεα
πρωταθληματα, και γραφει σε teamgame_inputs_ext.csv (ΔΕΝ πειραζει το locked
teamgame_inputs.csv). Καθε λιγκα-σεζον βαθμονομειται ΑΝΕΞΑΡΤΗΤΑ (per-league-season rescale)."""
import json, pandas as pd, numpy as np, glob, os, sys
from datetime import datetime
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass

def isodate(s):
    try: return datetime.strptime(s.replace(' UTC',''),'%a, %b %d, %Y, %H:%M').strftime('%Y-%m-%d')
    except Exception: return s[:10]

NEW=['Eredivisie','Bundesliga2','PrimeiraLiga','GreeceSL',
     'Championship','ScottishPrem','SerieB','LaLiga2','Ligue2','Belgium',
     'DanishSuperLiga','SwissSuperleague','AustrianBundesliga','Eliteserien','Allsvenskan','Ekstraklasa']
LEAGUES=['EPL','LaLiga','SerieA','Bundesliga','Ligue1']+NEW   # + τα νεα υποψηφια
SEASONS=sorted({os.path.basename(p)[:-5].split('_')[-1]
                for lg in LEAGUES for p in glob.glob(f'data_{lg}_*.json')})

from shot_weight import phase_weights   # 16/12/2026: σωστος Caley + ενωση σουτ ιδιας φασης (ριμπαουντ), ενας τυπος παντου

rows=[]
for lg in LEAGUES:
    for sea in SEASONS:
        path=f'data_{lg}_{sea}.json'
        if not os.path.exists(path): continue
        d=json.load(open(path,encoding='utf-8'))
        for mid,m in d.items():
            hid=int(m['home']['id']); aid=int(m['away']['id'])
            if m['hs'] is None or m['as'] is None: continue
            agg={hid:dict(np_raw=0.0,np_comp=0.0,pen=0,ns=0),
                 aid:dict(np_raw=0.0,np_comp=0.0,pen=0,ns=0)}
            for s, _pw in zip(m['shots'], phase_weights(m['shots'])):
                xg=s.get('xg')
                if xg is None: continue
                tid=s.get('tid')
                if tid not in agg: continue
                if s.get('sit')=='Penalty':
                    agg[tid]['pen']+=1
                else:
                    agg[tid]['np_raw']+=xg
                    agg[tid]['np_comp']+=xg*_pw
                    agg[tid]['ns']+=1
            ft=95; dis_home=0.0; dis_away=0.0
            for r in m['reds']:
                mn=r.get('min') or 0; dur=max(0,ft-mn)
                if r['home']: dis_home+=dur
                else: dis_away+=dur
            for is_home,tid,opp,gf,dis_self,dis_opp in [
                (1,hid,aid,m['hs'],dis_home,dis_away),
                (0,aid,hid,m['as'],dis_away,dis_home)]:
                a=agg[tid]
                red_xg=0.0083*dis_opp - 0.5*0.0083*dis_self
                rows.append(dict(league=lg,season=sea,mid=mid,date=isodate(m['date']),
                    team=tid,opp=opp,is_home=is_home,gf=gf,
                    np_raw=a['np_raw'],np_comp=a['np_comp'],pen=a['pen'],ns=a['ns'],red_xg=red_xg))

df=pd.DataFrame(rows)
df['comp_np_scaled']=df['np_comp']
inv=[]
for (lg,sea),g in df.groupby(['league','season']):
    sf=g.np_raw.sum()/g.np_comp.sum()
    mk=(df.league==lg)&(df.season==sea)
    df.loc[mk,'comp_np_scaled']=df.loc[mk,'np_comp']*sf
    df.loc[mk,'sf']=sf
    # invariant check: Σcomp_np_scaled πρεπει == Σnp_raw
    inv.append((lg,sea,g.np_raw.sum(),(df.loc[mk,'comp_np_scaled']).sum()))
df['xg_model']=df['comp_np_scaled']+0.25*df['pen']+df['red_xg']
df['ns_eff']=df['ns']+df['pen']+(df['red_xg'].abs()/0.10)
df['xgps']=df['xg_model']/df['ns_eff'].clip(lower=1)
df=df.sort_values(['league','season','date','mid','is_home'])
df.to_csv('teamgame_inputs_ext.csv',index=False)
print(f"teamgame_inputs_ext: {len(df)} γραμμες ({len(df)//2} ματς)")
print("\nRESCALE INVARIANT (Σraw_np vs Σcomp_scaled, max|dev| στα νεα):")
maxdev=max(abs((c-r)/r*100) for lg,sea,r,c in inv if lg in NEW)
print(f"  max|deviation| = {maxdev:.6f}%")
print("\nΜεσο xG_model/ομαδα ανα λιγκα-σεζον (νεα):")
sub=df[df.league.isin(NEW)]
print(sub.groupby(['league','season']).xg_model.mean().round(3).unstack())
