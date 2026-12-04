import re,html
def clean(x): return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',x))).strip()
def parse(h):
    h=re.sub(r'<script.*?</script>','',h,flags=re.S)
    h=h[h.find("<table class='gHead01"):]
    i=h.find('<tbody>')
    heads=re.findall(r'\d{4}/\d{2}(?:\(E\))?',clean(h[:i]))
    rows={}
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>',h[i:],re.S):
        t=re.findall(r'<th[^>]*>(.*?)</th>',tr,re.S)
        if not t: continue
        rows[clean(t[0])]=[clean(x) for x in re.findall(r'<td[^>]*>(.*?)</td>',tr,re.S)]
    return {'heads':heads,'rows':rows}
