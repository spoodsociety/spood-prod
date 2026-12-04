import json,sys,re
def load(path):
    s=open(path).read()
    # wrapper: {"result":"...text..."} or plain text
    try:
        s=json.loads(s)["result"]
    except Exception: pass
    a=s.index('>\n',s.index('<untrusted-data'))+2
    b=s.rindex('</untrusted-data')
    return json.loads(s[a:b])
if __name__=="__main__":
    d=load(sys.argv[1]); json.dump(d,open(sys.argv[2],'w'))
    print(type(d), len(d), list(d[0].keys()) if isinstance(d,list) else '')
