"""Repeat the earlier paired direct text test. Credentials are only read from a terminal."""
import concurrent.futures, datetime, getpass, json, time
import requests

def probe(pair):
 k,label,i=pair
 m="gpt-6.2-sol"
 result={"key_label":label,"round":i,"model":m}
 start=time.perf_counter()
 try:
  with requests.Session() as c:
   c.trust_env=False
   res=c.post("https://codebot.one/v1/responses",headers={"Authorization":"Bearer "+k},json={"model":m,"instructions":"Return only OK.","input":[{"role":"user","content":[{"type":"input_text","text":"Say OK."}]}],"reasoning":{"effort":"high"},"store":False},allow_redirects=False,timeout=(12,55))
   result["http"]=res.status_code
   data=res.json()
   if not isinstance(data,dict):data={}
   if res.status_code==200:
    result["status"]=data.get("status")
    result["model_returned"]=data.get("model")
    result["expected_text"]=any(p.get("text","").strip()=="OK" for a in data.get("output",[]) for p in a.get("content",[]) if p.get("type")=="output_text")
    result["nonempty"]=any(p.get("text","").strip() for a in data.get("output",[]) for p in a.get("content",[]) if p.get("type")=="output_text")
 except Exception as exc:
  result["exception"]=type(exc).__name__
 result["s"]=round(time.perf_counter()-start,2)
 result["utc"]=datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S")
 return result

if __name__=="__main__":
 labels=("previous","current")
 keys=[getpass.getpass(label+" (hidden): ") for label in labels]
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
  for i in range(1,6):
   for row in pool.map(probe,[(key,label,i) for key,label in zip(keys,labels)]):
    print(json.dumps(row),flush=True)

