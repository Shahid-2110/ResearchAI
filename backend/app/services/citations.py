import re
from urllib.parse import quote
import httpx

def lookup(doi):
    if not re.fullmatch(r'10\.\d{4,9}/\S+',doi): raise ValueError('Enter a valid DOI.')
    r=httpx.get('https://api.crossref.org/works/'+quote(doi,safe=''),timeout=15,headers={'User-Agent':'ResearchAI/0.1 (student research project)'})
    r.raise_for_status(); m=r.json()['message']
    return {'doi':m.get('DOI',doi),'title':(m.get('title') or [''])[0],'authors':m.get('author',[]),'year':(m.get('issued',{}).get('date-parts') or [[None]])[0][0],'venue':(m.get('container-title') or [''])[0],'volume':m.get('volume',''),'issue':m.get('issue',''),'pages':m.get('page',''),'type':m.get('type','')}

def format_citation(m,style):
    # Basic plain-text formats; not a full CSL implementation.
    names=[a.get('name') or ', '.join(filter(None,[a.get('family',''),' '.join(w[0]+'.' for w in a.get('given','').split())])) for a in m['authors']]
    authors='; '.join(names) or '[Author unavailable]'
    year=m['year'] or 'n.d.'; title=m['title']; venue=m['venue']; url='https://doi.org/'+m['doi']
    details=', '.join(str(x) for x in [venue,m['volume'],m['issue'],m['pages']] if x)
    if style=='IEEE': return f'{authors}, “{title},” {details}, {year}. {url}'
    if style=='MLA': return f'{authors}. “{title}.” {details}, {year}. {url}'
    if style=='Chicago': return f'{authors}. {year}. “{title}.” {details}. {url}'
    return f'{authors} ({year}). {title}. {details}. {url}'
