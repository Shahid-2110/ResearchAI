import re
import fitz
from ..config import MAX_PAGES

def parse_pdf(data):
    if not data.startswith(b'%PDF-'):
        raise ValueError('Not a valid PDF file.')
    try:
        with fitz.open(stream=data, filetype='pdf') as doc:
            if doc.needs_pass: raise ValueError('Encrypted PDFs are unsupported.')
            if len(doc) > MAX_PAGES: raise ValueError('Maximum 100 pages.')
            pages = [{'page': i+1, 'text': p.get_text(sort=True)} for i,p in enumerate(doc)]
            title = (doc.metadata or {}).get('title') or ''
    except (RuntimeError, fitz.FileDataError) as e:
        raise ValueError('Unreadable PDF.') from e
    if sum(len(p['text'].strip()) for p in pages) < 80:
        raise ValueError('Insufficient text. Scanned PDFs require OCR.')
    first = pages[0]['text']
    doi = re.search(r'10\.\d{4,9}/[^\s<>"\]]+', first, re.I)
    return {'title': title.strip(), 'doi_candidate': doi.group().rstrip('.,;)') if doi else '', 'pages': pages}
