"""Two language-model decisions: title shortlist, then description/value review."""
import argparse
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
import ai_review
import smart
import watch

def run(config,dry_run=False):
    state_path=Path('data/state.json')
    state=json.loads(state_path.read_text()) if state_path.exists() else {}
    seen=set(state.get('seen',[]))
    reviewed=state.get('reviewed',{}) if state.get('mode')=='ai-v1' else {}
    descriptions=state.get('descriptions',{})
    market=state.get('market',{})
    now=time.time()
    request_count=0
    def fetch(url):
        nonlocal request_count
        if request_count: time.sleep(3)
        request_count+=1
        return watch.retrieve(url)
    def search(query,capped=True):
        params={'search_text':query,'currency':'EUR','order':'newest_first'}
        if capped: params['price_to']=config['price_max']
        return watch.parse(fetch(watch.BASE+'/catalog/3661?'+urlencode(params)))
    by_id={}
    # Six recent unseen results per query give the first model a manageable,
    # varied catalogue. The model, not the old whitelist, chooses finalists.
    for query in config['queries']:
        taken=0
        items=search(query)
        for item in items:
            previous=reviewed.get(item['id'],{})
            recent=previous.get('price')==item['price'] and now-previous.get('time',0)<43200
            if item['id'] in seen or recent or not 0<item['price']<=min(35,config['price_max']):
                continue
            by_id[item['id']]=item
            taken+=1
            if taken>=6: break
    if not by_id:
        print('No unseen candidate listings.')
        return
    titles=[{'id':i['id'],'title':i['title'],'price':i['price']} for i in by_id.values()]
    shortlist,elapsed,usage=ai_review.shortlist(titles,8)
    print(f'AI shortlisted {len(shortlist)} of {len(titles)} titles in {elapsed}s; usage={usage}')
    detail_items=[]
    complete={}
    for choice in shortlist:
        item=by_id[choice['id']]
        cached=descriptions.get(item['id'])
        if cached and now-cached['time']<21600:
            desc=cached['text']
        else:
            try: desc=smart.description(fetch(item['url']))
            except HTTPError as exc:
                if exc.code not in (404,410): raise
                continue
            except ValueError: continue
            descriptions[item['id']]={'time':now,'text':desc}
        # A hard safety exclusion and spending limit remain outside model control.
        if smart.DANGER.search(smart.norm(desc+' '+item['title'])): continue
        comps=[]
        query=choice['model_query'].strip()
        if query:
            cached=market.get(query)
            if cached and now-cached['time']<43200:
                raw=cached['items']
            else:
                raw=search(query,capped=False)
                market[query]={'time':now,'items':raw}
            comps=[{'title':o['title'],'price':o['price']} for o in raw if o['id']!=item['id']][:6]
        complete[item['id']]=dict(item,description=desc)
        detail_items.append({'id':item['id'],'title':item['title'],'price':item['price'],
                             'description':desc[:1100],'comparable_asks':comps})
    findings=[]
    if detail_items:
        records,elapsed,usage=ai_review.review(detail_items)
        print(f'AI reviewed {len(detail_items)} descriptions in {elapsed}s; usage={usage}')
        for r in records:
            item=complete[r['id']]
            print(f"AI decision: {r['id']} {r['decision']} {r['score']} — {r['reason']}")
            if r['decision']=='pass' or r['score']<75: continue
            if r['decision']=='repair' and item['price']>3: continue
            # Do not let the model disguise an explicitly uncertain/defective
            # phone as ready to use to get around the repair cap.
            text=smart.norm(item['title']+' '+item['description'])
            defective=bool(smart.RISK.search(text) or smart.UNCERTAIN.search(text) or smart.LITHUANIAN_REPAIR.search(text))
            if defective and (r['decision']!='repair' or item['price']>3): continue
            risks='; '.join(str(x)[:120] for x in r['risks'][:4])
            why=f"AI pick: {r['decision']} · Qwen3-8B\n{r['reason'][:450]}"
            if risks: why+='\nRisks: '+risks
            why+='\nFees/shipping extra. AI opinion; resale value and demand are unverified.'
            findings.append(dict(item,score=r['score'],reason=why,decision=r['decision']))
    findings.sort(key=lambda i:i['score'],reverse=True)
    selected=[]
    repairs=0
    for item in findings:
        if item['decision']=='repair':
            repairs+=1
            if repairs>1: continue
        selected.append(item)
        if len(selected)>=config.get('max_alerts_per_run',3): break
    if dry_run:
        print(json.dumps(selected,ensure_ascii=False,indent=2))
        return
    # Cache negative decisions, but leave qualifying unsent items eligible for
    # retry after the alert cap or a failed delivery.
    qualifying={i['id'] for i in findings}
    for ident,item in by_id.items():
        if ident not in qualifying:
            reviewed[ident]={'time':now,'price':item['price']}
    webhook=os.environ.get('DISCORD_WEBHOOK_URL','')
    if not webhook: raise RuntimeError('Missing Discord secret')
    try:
        for item in selected:
            watch.send(webhook,[item])
            seen.add(item['id'])
            print(f"Discord accepted AI find: {item['title']}")
            time.sleep(2)
    finally:
        state_path.parent.mkdir(exist_ok=True)
        tmp=state_path.with_suffix('.tmp')
        tmp.write_text(json.dumps({'mode':'ai-v1','seen':sorted(seen)[-20000:],'pending':{},
            'reviewed':{k:v for k,v in reviewed.items() if now-v['time']<43200},
            'descriptions':{k:v for k,v in descriptions.items() if now-v['time']<21600},
            'market':{k:v for k,v in market.items() if now-v['time']<43200}}),encoding='utf-8')
        tmp.replace(state_path)
    print(f'AI selected {len(selected)} alerts; {request_count} catalogue/detail requests.')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args()
    run(json.loads(Path('config.json').read_text(encoding='utf-8')),args.dry_run)
