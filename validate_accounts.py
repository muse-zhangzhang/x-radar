import urllib.request, json, time, os
from concurrent.futures import ThreadPoolExecutor
CAND={
"大公司官方":(20,["OpenAI","AnthropicAI","xai","GoogleDeepMind","MetaAI","MistralAI","deepseek_ai","QwenLM","huggingface","nvidia","Microsoft","GoogleAI","PerplexityAI","cursor_ai","OpenAIDevs","claudeai","grok","runwayml","elevenlabsio","midjourney","StabilityAI","cohere","AIatMeta","Replit","vercel","supabase","Cloudflare","Docker"]),
"研究员/创始人":(20,["sama","gdb","karpathy","ylecun","AndrewYNg","demishassabis","elonmusk","JeffDean","fchollet","hardmaru","drfeifei","ilyasut","amasad","swyx","simonw","natfriedman","rauchg","dhh","paulg","garrytan","AravSrinivas","ClementDelangue","jeremyphoward","soumithchintala","lucasbeyerml","rasbt"]),
"海外独立开发者":(20,["levelsio","marclou","dannypostma","tdinh_me","arvidkahl","patio11","rrhoover","IndieHackers","mubashariqbal","chddaniel","jasonleowsg","DagobertRenouf","anthilemoon","tibo_maker","damengchen","yongfook","jdnoc","benln","csallen","marc_louvion","nicolasbouliane","thepatwalls","dvassallo","shl","ajlkn"]),
"羊毛号":(15,["Wario64","slickdeals","ggdeals","IsThereAnyDeal","CheapAssGamer","DoctorofCredit","thepointsguy","OneMileataTime","FrequentMiler","DannyDealGuru","ClarkDeals","DealNews","BensBargains","Dealmoon","dealabs","LootBoy","TechDeals","ViewFromTheWing","KinjaDeals","dealmoonca","TheDealGuy","SlickdealsDeals"]),
"技术号":(25,["github","langchainai","llama_index","ollama","ycombinator","ProductHunt","TechCrunch","verge","WIRED","arstechnica","ThePracticalDev","hashnode","freeCodeCamp","javascript","typescript","reactjs","nextjs","tailwindcss","kubernetesio","rustlang","golang","ThePSF","nodejs","deno_land","bunjavascript","biomejs","vite_js","OpenAIdevs2","hackernews","ShowHN"]),
}
# dedupe across categories preserving first
seen=set()
for cat,(n,lst) in CAND.items():
    CAND[cat]=(n,[x for x in lst if not (x.lower() in seen or seen.add(x.lower()))])

def fetch(handle):
    url=f"https://api.fxtwitter.com/2/profile/{handle}"
    for attempt in range(3):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 x-radar"})
            with urllib.request.urlopen(req,timeout=15) as r:
                d=json.loads(r.read()); u=d.get("user") or {}
                if d.get("code")==200 and u.get("followers") is not None:
                    return {"handle":u.get("screen_name",handle),"name":u.get("name"),"followers":u.get("followers"),"verified":True,"http":200}
                return {"handle":handle,"verified":False,"error":str(d)[:200]}
        except Exception as e:
            if attempt==2: return {"handle":handle,"verified":False,"error":str(e)}
            time.sleep(1.5*(attempt+1))

out={"generated_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"source":"FxTwitter API /2/profile/:handle","categories":{},"accounts":[],"rejected":[]}
# 并发验证全部候选(5并发, 低于官方1000/min限流)
jobs=[(cat,h) for cat,(need,lst) in CAND.items() for h in lst]
with ThreadPoolExecutor(max_workers=5) as ex:
    results=list(ex.map(lambda j:(j[0],fetch(j[1])),jobs))
# 失败的隔一轮重试一次(接口偶发404/500)
failed=[(cat,r["handle"]) for cat,r in results if not r["verified"]]
if failed:
    time.sleep(5)
    with ThreadPoolExecutor(max_workers=3) as ex:
        retry=list(ex.map(lambda j:(j[0],fetch(j[1])),failed))
    rmap={(c,r["handle"].lower()):r for c,r in retry}
    results=[(c, rmap.get((c,r["handle"].lower()),r) if not r["verified"] else r) for c,r in results]
for cat,(need,lst) in CAND.items():
    got=[]
    for c,r in results:
        if c!=cat: continue
        print(cat,r["handle"],r.get("verified"),r.get("followers"),flush=True)
        if r["verified"] and len(got)<need and (r.get("followers") or 0)>0:
            r=dict(r); r["category"]=cat; got.append(r); out["accounts"].append(r)
        elif not r["verified"] or (r.get("followers") or 0)==0:
            r=dict(r); r["category"]=cat; out["rejected"].append(r)
    out["categories"][cat]={"target":need,"verified":len(got)}
out["total"]=len(out["accounts"])
with open(os.path.expanduser("~/workspace/team/muqi/x-radar/accounts.json"),"w") as f: json.dump(out,f,ensure_ascii=False,indent=1)
print(json.dumps(out["categories"],ensure_ascii=False), "total",out["total"],"rejected",len(out["rejected"]))
