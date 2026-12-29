"""Local resale search dashboard backed only by authorized live providers."""
import os, json, io, re
from urllib.parse import quote_plus
import requests
import pandas as pd
from flask import Flask, request, jsonify, send_from_directory, Response
from dotenv import load_dotenv
from providers import apify_search, facebook_search

app = Flask(__name__, static_folder='static')
load_dotenv()
PLATFORMS = ['Poshmark', 'Mercari', 'Depop', 'Vinted', 'Facebook']
SEARCH = {'Poshmark':'https://poshmark.com/search?query=', 'Mercari':'https://www.mercari.com/search/?keyword=', 'Depop':'https://www.depop.com/search/?q=', 'Vinted':'https://www.vinted.com/catalog?search_text=', 'Facebook':'https://www.facebook.com/marketplace/search/?query='}
COLUMNS = ['platform','title','price','currency','image','url','description','brand','category']

BRANDS = (
    'Nike','Adidas','Gucci','Louis Vuitton','Prada','Chanel','Burberry','Coach',
    'Levi\'s','Levis','Carhartt','The North Face','North Face','Patagonia','Fendi',
    'Versace','Balenciaga','Converse','Jordan','New Balance','Supreme','Vans',
    'Dior','Ralph Lauren','Tommy Hilfiger','Lululemon','Polo','Puma','Reebok',
)

CATEGORIES = (
    ('Shoes','shoe|sneaker|boot|heel|loafer|sandals?|trainer'),
    ('Purses','purse|handbag|shoulder bag|tote|crossbody|wallet'),
    ('Jackets','jacket|coat|blazer|bomber|parka|windbreaker'),
    ('Jeans','jeans?|denim'),
    ('Shirts','shirt|tee|t-shirt|tshirt|blouse|top'),
    ('Dresses','dress|gown|romper'),
    ('Pants','pants?|trouser|sweatpants|leggings'),
    ('Sweaters','sweater|sweatshirt|hoodie|cardigan|jumper'),
    ('Jewelry','jewelry|jewellery|necklace|bracelet|ring|earring'),
)

def infer_brand(title):
    text=title.lower()
    for brand in BRANDS:
        if re.search(rf'(?<!\w){re.escape(brand.lower())}(?!\w)',text):
            return brand
    return 'Unknown'

def infer_category(title,description=''):
    text=f'{title} {description}'.lower()
    for category, pattern in CATEGORIES:
        if re.search(rf'\b(?:{pattern})\b',text):
            return category
    return 'Other'

def parse_price(value):
    text=str(value or '').strip()
    if not text:
        return None,''
    found=re.search(r'[-+]?(?:\d{1,3}(?:,\d{3})*|\d+)(?:\.\d+)?',text)
    number=float(found.group(0).replace(',','')) if found else None
    currency=''
    upper=text.upper()
    if 'CAD' in upper or re.search(r'(?<!\\w)C\\
    return number,currency

def normalize(platform, records):
    out=[]
    for r in records:
        if not isinstance(r,dict): continue
        title=str(r.get('title') or r.get('name') or '').strip()
        url=str(r.get('url') or r.get('link') or '').strip()
        if not title or not url.startswith(('https://','http://')): continue
        image=r.get('image') or r.get('image_url') or r.get('thumbnail') or ''
        if isinstance(image,dict): image=image.get('url','')
        price=r.get('price','')
        currency=r.get('currency') or ''
        if isinstance(price,dict):
            currency=price.get('currency') or currency
            price=price.get('amount',price.get('value',''))
        out.append(dict(platform=platform,title=title,price=str(price),currency=str(currency),image=str(image),url=url,description=str(r.get('description') or '')))
    return out

def _csv_safe(value):
    if isinstance(value,str) and value and value[0] in ('=','+','-','@','\t','\r'):
        return "'"+value
    return value

def clean(rows):
    df=pd.DataFrame(rows,columns=COLUMNS)
    if df.empty: return []
    for col in COLUMNS: df[col]=df[col].fillna('').astype(str).str.strip()
    df=df[(df.title!='') & (df.url.str.startswith(('https://','http://')))]
    df=df.drop_duplicates(subset=['url'],keep='first')
    df['brand']=df.apply(lambda r: infer_brand(r['title']) if r['brand'] in ('','Unknown') else r['brand'],axis=1)
    df['category']=df.apply(lambda r: infer_category(r['title'],r['description']),axis=1)
    parsed=df['price'].apply(parse_price)
    df['price_numeric']=parsed.apply(lambda item:item[0])
    df['currency']=df.apply(
        lambda r: r['currency'].upper() if r['currency'] else parsed.loc[r.name][1],
        axis=1
    )
    df['price']=df.apply(
        lambda r: f"{r['price_numeric']:.2f}" if pd.notna(r['price_numeric']) else '',
        axis=1
    )
    df=df.sort_values(['price_numeric','platform','title'],na_position='last',kind='stable')
    df=df.reset_index(drop=True)
    return json.loads(df.where(pd.notna(df),None).to_json(orient='records'))

@app.get('/')
def index(): return send_from_directory('static','index.html')

@app.get('/api/health')
def health():
    return jsonify(
        status='ok',
        apify_configured=bool(os.getenv('APIFY_TOKEN','').strip()),
        searchapi_configured=bool(os.getenv('SEARCHAPI_KEY','').strip()),
    )

@app.get('/api/search')
def search():
    query=request.args.get('q','').strip()[:120]
    if not query: return jsonify(error='Enter a search term'),400
    try:
        raw, statuses = apify_search(query)
        fb, fb_status = facebook_search(query)
    except Exception as exc:
        return jsonify(error=f'Provider search failed: {exc}'),500
    statuses.append(fb_status)
    rows=[]
    for platform in PLATFORMS:
        rows.extend(normalize(platform,[r for r in raw+fb if isinstance(r,dict) and str(r.get('platform','')).lower()==platform.lower()]))
    return jsonify(query=query,listings=clean(rows),sources=statuses,search_links={p:SEARCH[p]+quote_plus(query) for p in PLATFORMS})

@app.post('/api/export')
def export():
    data=request.get_json(silent=True) or {}
    rows=data.get('listings',[])
    if not isinstance(rows,list) or len(rows)>1000: return jsonify(error='Invalid listings'),400
    cleaned=clean([r for r in rows if isinstance(r,dict)])
    df=pd.DataFrame(cleaned,columns=COLUMNS+['price_numeric'])
    for col in COLUMNS:
        df[col]=df[col].apply(_csv_safe)
    return Response(df.to_csv(index=False),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=resale_listings.csv'})

def get_port(default=5000):
    raw=os.getenv('PORT','').strip()
    if not raw:
        return default
    try:
        port=int(raw)
    except ValueError:
        return default
    return port if 1 <= port <= 65535 else default

if __name__=='__main__':
    app.run(host='127.0.0.1',port=get_port(),debug=False)
, text, re.I):
        currency='CAD'
    elif 'AUD' in upper or re.search(r'(?<!\\w)A\\
    return number,currency

def normalize(platform, records):
    out=[]
    for r in records:
        if not isinstance(r,dict): continue
        title=str(r.get('title') or r.get('name') or '').strip()
        url=str(r.get('url') or r.get('link') or '').strip()
        if not title or not url.startswith(('https://','http://')): continue
        image=r.get('image') or r.get('image_url') or r.get('thumbnail') or ''
        if isinstance(image,dict): image=image.get('url','')
        price=r.get('price','')
        if isinstance(price,dict): price=price.get('amount',price.get('value',''))
        out.append(dict(platform=platform,title=title,price=str(price),currency=str(r.get('currency') or ''),image=str(image),url=url,description=str(r.get('description') or '')))
    return out

def _csv_safe(value):
    if isinstance(value,str) and value and value[0] in ('=','+','-','@','\t','\r'):
        return "'"+value
    return value

def clean(rows):
    df=pd.DataFrame(rows,columns=COLUMNS)
    if df.empty: return []
    for col in COLUMNS: df[col]=df[col].fillna('').astype(str).str.strip()
    df=df[(df.title!='') & (df.url.str.startswith(('https://','http://')))]
    df=df.drop_duplicates(subset=['url'],keep='first')
    df['brand']=df.apply(lambda r: infer_brand(r['title']) if r['brand'] in ('','Unknown') else r['brand'],axis=1)
    df['category']=df.apply(lambda r: infer_category(r['title'],r['description']),axis=1)
    parsed=df['price'].apply(parse_price)
    df['price_numeric']=parsed.apply(lambda item:item[0])
    df['currency']=df.apply(
        lambda r: r['currency'].upper() if r['currency'] else parsed.loc[r.name][1],
        axis=1
    )
    df['price']=df.apply(
        lambda r: f"{r['price_numeric']:.2f}" if pd.notna(r['price_numeric']) else '',
        axis=1
    )
    df=df.sort_values(['price_numeric','platform','title'],na_position='last',kind='stable')
    df=df.reset_index(drop=True)
    return json.loads(df.where(pd.notna(df),None).to_json(orient='records'))

@app.get('/')
def index(): return send_from_directory('static','index.html')

@app.get('/api/health')
def health():
    return jsonify(
        status='ok',
        apify_configured=bool(os.getenv('APIFY_TOKEN','').strip()),
        searchapi_configured=bool(os.getenv('SEARCHAPI_KEY','').strip()),
    )

@app.get('/api/search')
def search():
    query=request.args.get('q','').strip()[:120]
    if not query: return jsonify(error='Enter a search term'),400
    try:
        raw, statuses = apify_search(query)
        fb, fb_status = facebook_search(query)
    except Exception as exc:
        return jsonify(error=f'Provider search failed: {exc}'),500
    statuses.append(fb_status)
    rows=[]
    for platform in PLATFORMS:
        rows.extend(normalize(platform,[r for r in raw+fb if isinstance(r,dict) and str(r.get('platform','')).lower()==platform.lower()]))
    return jsonify(query=query,listings=clean(rows),sources=statuses,search_links={p:SEARCH[p]+quote_plus(query) for p in PLATFORMS})

@app.post('/api/export')
def export():
    data=request.get_json(silent=True) or {}
    rows=data.get('listings',[])
    if not isinstance(rows,list) or len(rows)>1000: return jsonify(error='Invalid listings'),400
    cleaned=clean([r for r in rows if isinstance(r,dict)])
    df=pd.DataFrame(cleaned,columns=COLUMNS+['price_numeric'])
    for col in COLUMNS:
        df[col]=df[col].apply(_csv_safe)
    return Response(df.to_csv(index=False),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=resale_listings.csv'})

def get_port(default=5000):
    raw=os.getenv('PORT','').strip()
    if not raw:
        return default
    try:
        port=int(raw)
    except ValueError:
        return default
    return port if 1 <= port <= 65535 else default

if __name__=='__main__':
    app.run(host='127.0.0.1',port=get_port(),debug=False)
, text, re.I):
        currency='AUD'
    elif 'USD' in upper or 'US
    return number,currency

def normalize(platform, records):
    out=[]
    for r in records:
        if not isinstance(r,dict): continue
        title=str(r.get('title') or r.get('name') or '').strip()
        url=str(r.get('url') or r.get('link') or '').strip()
        if not title or not url.startswith(('https://','http://')): continue
        image=r.get('image') or r.get('image_url') or r.get('thumbnail') or ''
        if isinstance(image,dict): image=image.get('url','')
        price=r.get('price','')
        if isinstance(price,dict): price=price.get('amount',price.get('value',''))
        out.append(dict(platform=platform,title=title,price=str(price),currency=str(r.get('currency') or ''),image=str(image),url=url,description=str(r.get('description') or '')))
    return out

def _csv_safe(value):
    if isinstance(value,str) and value and value[0] in ('=','+','-','@','\t','\r'):
        return "'"+value
    return value

def clean(rows):
    df=pd.DataFrame(rows,columns=COLUMNS)
    if df.empty: return []
    for col in COLUMNS: df[col]=df[col].fillna('').astype(str).str.strip()
    df=df[(df.title!='') & (df.url.str.startswith(('https://','http://')))]
    df=df.drop_duplicates(subset=['url'],keep='first')
    df['brand']=df.apply(lambda r: infer_brand(r['title']) if r['brand'] in ('','Unknown') else r['brand'],axis=1)
    df['category']=df.apply(lambda r: infer_category(r['title'],r['description']),axis=1)
    parsed=df['price'].apply(parse_price)
    df['price_numeric']=parsed.apply(lambda item:item[0])
    df['currency']=df.apply(
        lambda r: r['currency'].upper() if r['currency'] else parsed.loc[r.name][1],
        axis=1
    )
    df['price']=df.apply(
        lambda r: f"{r['price_numeric']:.2f}" if pd.notna(r['price_numeric']) else '',
        axis=1
    )
    df=df.sort_values(['price_numeric','platform','title'],na_position='last',kind='stable')
    df=df.reset_index(drop=True)
    return json.loads(df.where(pd.notna(df),None).to_json(orient='records'))

@app.get('/')
def index(): return send_from_directory('static','index.html')

@app.get('/api/health')
def health():
    return jsonify(
        status='ok',
        apify_configured=bool(os.getenv('APIFY_TOKEN','').strip()),
        searchapi_configured=bool(os.getenv('SEARCHAPI_KEY','').strip()),
    )

@app.get('/api/search')
def search():
    query=request.args.get('q','').strip()[:120]
    if not query: return jsonify(error='Enter a search term'),400
    try:
        raw, statuses = apify_search(query)
        fb, fb_status = facebook_search(query)
    except Exception as exc:
        return jsonify(error=f'Provider search failed: {exc}'),500
    statuses.append(fb_status)
    rows=[]
    for platform in PLATFORMS:
        rows.extend(normalize(platform,[r for r in raw+fb if isinstance(r,dict) and str(r.get('platform','')).lower()==platform.lower()]))
    return jsonify(query=query,listings=clean(rows),sources=statuses,search_links={p:SEARCH[p]+quote_plus(query) for p in PLATFORMS})

@app.post('/api/export')
def export():
    data=request.get_json(silent=True) or {}
    rows=data.get('listings',[])
    if not isinstance(rows,list) or len(rows)>1000: return jsonify(error='Invalid listings'),400
    cleaned=clean([r for r in rows if isinstance(r,dict)])
    df=pd.DataFrame(cleaned,columns=COLUMNS+['price_numeric'])
    for col in COLUMNS:
        df[col]=df[col].apply(_csv_safe)
    return Response(df.to_csv(index=False),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=resale_listings.csv'})

def get_port(default=5000):
    raw=os.getenv('PORT','').strip()
    if not raw:
        return default
    try:
        port=int(raw)
    except ValueError:
        return default
    return port if 1 <= port <= 65535 else default

if __name__=='__main__':
    app.run(host='127.0.0.1',port=get_port(),debug=False)
 in upper:
        currency='USD'
    elif '€' in text or 'EUR' in upper:
        currency='EUR'
    elif '£' in text or 'GBP' in upper:
        currency='GBP'
    # A bare dollar sign is ambiguous across USD, CAD, AUD, and other currencies.
    return number,currency

def normalize(platform, records):
    out=[]
    for r in records:
        if not isinstance(r,dict): continue
        title=str(r.get('title') or r.get('name') or '').strip()
        url=str(r.get('url') or r.get('link') or '').strip()
        if not title or not url.startswith(('https://','http://')): continue
        image=r.get('image') or r.get('image_url') or r.get('thumbnail') or ''
        if isinstance(image,dict): image=image.get('url','')
        price=r.get('price','')
        if isinstance(price,dict): price=price.get('amount',price.get('value',''))
        out.append(dict(platform=platform,title=title,price=str(price),currency=str(r.get('currency') or ''),image=str(image),url=url,description=str(r.get('description') or '')))
    return out

def _csv_safe(value):
    if isinstance(value,str) and value and value[0] in ('=','+','-','@','\t','\r'):
        return "'"+value
    return value

def clean(rows):
    df=pd.DataFrame(rows,columns=COLUMNS)
    if df.empty: return []
    for col in COLUMNS: df[col]=df[col].fillna('').astype(str).str.strip()
    df=df[(df.title!='') & (df.url.str.startswith(('https://','http://')))]
    df=df.drop_duplicates(subset=['url'],keep='first')
    df['brand']=df.apply(lambda r: infer_brand(r['title']) if r['brand'] in ('','Unknown') else r['brand'],axis=1)
    df['category']=df.apply(lambda r: infer_category(r['title'],r['description']),axis=1)
    parsed=df['price'].apply(parse_price)
    df['price_numeric']=parsed.apply(lambda item:item[0])
    df['currency']=df.apply(
        lambda r: r['currency'].upper() if r['currency'] else parsed.loc[r.name][1],
        axis=1
    )
    df['price']=df.apply(
        lambda r: f"{r['price_numeric']:.2f}" if pd.notna(r['price_numeric']) else '',
        axis=1
    )
    df=df.sort_values(['price_numeric','platform','title'],na_position='last',kind='stable')
    df=df.reset_index(drop=True)
    return json.loads(df.where(pd.notna(df),None).to_json(orient='records'))

@app.get('/')
def index(): return send_from_directory('static','index.html')

@app.get('/api/health')
def health():
    return jsonify(
        status='ok',
        apify_configured=bool(os.getenv('APIFY_TOKEN','').strip()),
        searchapi_configured=bool(os.getenv('SEARCHAPI_KEY','').strip()),
    )

@app.get('/api/search')
def search():
    query=request.args.get('q','').strip()[:120]
    if not query: return jsonify(error='Enter a search term'),400
    try:
        raw, statuses = apify_search(query)
        fb, fb_status = facebook_search(query)
    except Exception as exc:
        return jsonify(error=f'Provider search failed: {exc}'),500
    statuses.append(fb_status)
    rows=[]
    for platform in PLATFORMS:
        rows.extend(normalize(platform,[r for r in raw+fb if isinstance(r,dict) and str(r.get('platform','')).lower()==platform.lower()]))
    return jsonify(query=query,listings=clean(rows),sources=statuses,search_links={p:SEARCH[p]+quote_plus(query) for p in PLATFORMS})

@app.post('/api/export')
def export():
    data=request.get_json(silent=True) or {}
    rows=data.get('listings',[])
    if not isinstance(rows,list) or len(rows)>1000: return jsonify(error='Invalid listings'),400
    cleaned=clean([r for r in rows if isinstance(r,dict)])
    df=pd.DataFrame(cleaned,columns=COLUMNS+['price_numeric'])
    for col in COLUMNS:
        df[col]=df[col].apply(_csv_safe)
    return Response(df.to_csv(index=False),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=resale_listings.csv'})

def get_port(default=5000):
    raw=os.getenv('PORT','').strip()
    if not raw:
        return default
    try:
        port=int(raw)
    except ValueError:
        return default
    return port if 1 <= port <= 65535 else default

if __name__=='__main__':
    app.run(host='127.0.0.1',port=get_port(),debug=False)
