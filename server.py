import http.server
import socketserver
import re
import urllib.parse
import json
import os
import hashlib
import time
import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor

PORT = int(os.environ.get("PORT", 8080))
USERS_FILE = "users.json"
PRIME_USERNAME = "prime"
PRIME_PASSWORD = "prime123"

# ── Users Management ──────────────────────────────────────────────
def load_users():
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return []

def save_users(users):
    with open(USERS_FILE, 'w', encoding='utf-8') as f:
        json.dump(users, f, indent=2, ensure_ascii=False)

def hash_password(password):
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def find_user(username):
    users = load_users()
    for u in users:
        if u.get('username', '').lower() == username.lower():
            return u
    return None

def get_fallback_catalog():
    return [
        {
            "id": 1,
            "title": "Prestige 5 Litres Svachh Nakshatra Plus Induction Base Inner Lid Hard Anodised Pressure Handi |Black",
            "images": [
                "https://m.media-amazon.com/images/I/713Kl1I0CyL._SL1500_.jpg",
                "https://m.media-amazon.com/images/I/61stfFZduNL._SL1000_.jpg",
                "https://m.media-amazon.com/images/I/61d5WlFUjUL._SL1000_.jpg"
            ],
            "original_price": 4155,
            "selling_price": 278,
            "discount": "",
            "specs": {
                "Brand": "Prestige",
                "Capacity": "5 litres",
                "Material": "HARD ANODISED ALUMINIUM",
                "Colour": "Black"
            },
            "about": [
                "India's First No-Mess Pressure Cooker",
                "Nakshatra Plus Hard Anodised Pressure Handi is designed to last longer"
            ]
        },
        {
            "id": 2,
            "title": "Crompton Hill Briz 1200 mm (48 inch) High Speed 3 Blade Ceiling Fan",
            "images": [
                "https://rukminim2.flixcart.com/image/612/612/xif0q/fan/v/s/w/hill-briz-basic-77-1-induction-ceiling-fan-1200-crompton-original-imahn2dhnzxzgrz7.jpeg?q=70",
                "https://rukminim2.flixcart.com/image/612/612/xif0q/fan/b/o/4/surebreeze-hillbriz-deco-52-1-ceiling-fan-1200-crompton-original-imah7hhwy5ezvnrx.jpeg?q=70",
                "https://rukminim2.flixcart.com/image/612/612/xif0q/fan/1/l/8/-original-imahchg9zfnkkweq.jpeg?q=70"
            ],
            "original_price": 17009,
            "selling_price": 399,
            "discount": "",
            "specs": {
                "Brand": "Crompton",
                "Model Name": "Hill Briz",
                "Sweep Size": "1200 mm",
                "Speed": "380 RPM"
            },
            "about": [
                "High-speed ceiling fan with 380 RPM speed",
                "Sturdy 100% copper motor for long-lasting performance"
            ]
        },
        {
            "id": 3,
            "title": "LG 28 L Convection Microwave Oven (MC2846SL, Silver)",
            "images": [
                "https://m.media-amazon.com/images/I/71qaGnOxACL._SX679_.jpg",
                "https://m.media-amazon.com/images/I/81pv6L-v-VL._SL1500_.jpg"
            ],
            "original_price": 4789,
            "selling_price": 378,
            "discount": "",
            "specs": {
                "Brand": "LG",
                "Capacity": "28 Litres",
                "Colour": "Silver"
            },
            "about": [
                "Convection: Can be used for baking along with grilling, reheating, defrosting and cooking"
            ]
        }
    ]

def is_valid_img_url(src):
    if not src:
        return False
    src_lower = src.lower()
    
    # Block data/base64 inline images
    if src_lower.startswith('data:') or 'base64' in src_lower or ';base64' in src_lower:
        return False
        
    # Block tracking, analytics, and pixels
    tracking_words = [
        'pixel', 'spacer', '1x1', 'blank.gif', 'doubleclick', 'google-analytics', 
        'facebook.com/tr', 'fbpx', 'hotjar', 'telemetry', 'analytics', 'click',
        'statcounter', 'track', 'beacon', 'tr?id='
    ]
    if any(tw in src_lower for tw in tracking_words):
        return False
        
    # Block payment, trust, badge, and non-product UI elements
    ui_and_trust_words = [
        'pay-latter', 'pay-later', 'gpay', 'paytm', 'phonepe', 'visa', 'mastercard', 
        'rupay', 'cod-icon', 'payment', 'secured', 'shield', 'trust', 'guarantee', 
        'badge', 'delivery', 'shipping', 'card', 'checkout', 'upi', 'razorpay',
        'ssl', 'norton', 'mcafee', 'logo', 'icon', 'arrow', 'banner', 'hero-bg'
    ]
    if any(uw in src_lower for uw in ui_and_trust_words):
        return False
        
    return True

def scrape_url(target_url):
    if not target_url.startswith('http'):
        target_url = 'http://' + target_url
    
    parsed = urllib.parse.urlparse(target_url)
    base_url = f"{parsed.scheme}://{parsed.netloc}"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
    }
    
    # 1. Try to fetch products.json directly first
    json_url = f"{base_url}/products.json"
    try:
        print(f"[Scraper] Trying direct JSON fetch: {json_url}")
        r = requests.get(json_url, headers=headers, timeout=5)
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, list) and len(data) > 0 and 'title' in data[0]:
                print(f"[Scraper] Successfully extracted {len(data)} products from products.json")
                return data
    except Exception as e:
        print(f"[Scraper] JSON extract failed: {e}")

    # 2. Check if this is a single product detail page
    is_single = any(x in target_url.lower() for x in ['/dp/', '/gp/', '/product/', '/product-details/', '/p/'])
    if is_single:
        try:
            print(f"[Scraper] Detected single product page: {target_url}")
            r = requests.get(target_url, headers=headers, timeout=10)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, 'html.parser')
                
                # Title
                title = ""
                title_el = soup.find('h1') or soup.find(id='productTitle') or soup.find(class_=re.compile(r'product-title|title|name'))
                if title_el:
                    title = title_el.get_text().strip()
                
                # Price
                price = 299
                price_el = soup.find(class_=re.compile(r'price-whole|price-amount|selling-price|price')) or soup.find(id='priceblock_ourprice') or soup.find(class_='a-price-whole')
                if price_el:
                    price_text = re.sub(r'[^\d]', '', price_el.get_text())
                    if price_text:
                        price = int(price_text)
                
                # Extract image list (slideshow)
                images = []
                
                # Amazon altImages or standard thumbnail galleries
                img_containers = soup.find_all(class_=re.compile(r'altImages|imageBlock|thumbs|gallery|carousel|slider|swiper'))
                for c in img_containers:
                    for img in c.find_all('img'):
                        src = img.get('src') or img.get('data-src') or img.get('data-a-dynamic-image')
                        if src and is_valid_img_url(src):
                            images.append(src)
                
                # Amazon script blocks containing image arrays
                for script in soup.find_all('script'):
                    content = script.string
                    if content and ('initial' in content or 'ImageBlock' in content):
                        matches = re.findall(r'https://images-na\.ssl-images-amazon\.com/images/I/[A-Za-z0-9_\-\.]+\.jpg', content)
                        for m in matches:
                            if is_valid_img_url(m) and m not in images:
                                images.append(m)
                        matches_m = re.findall(r'https://m\.media-amazon\.com/images/I/[A-Za-z0-9_\-\.]+\.jpg', content)
                        for m in matches_m:
                            if is_valid_img_url(m) and m not in images:
                                images.append(m)

                # Fallback to landing image
                main_img_el = soup.find(id='landingImage') or soup.find(class_=re.compile(r'main-image|featured-image|landing-image'))
                if main_img_el:
                    src = main_img_el.get('src') or main_img_el.get('data-src')
                    if src and is_valid_img_url(src):
                        images.insert(0, src)
                
                # Clean up URLs (deduplicate and filter thumbnails to high-res versions)
                clean_imgs = []
                for src in images:
                    if not is_valid_img_url(src):
                        continue
                    if "images-amazon.com" in src or "media-amazon.com" in src:
                        src = re.sub(r'\._[A-Z0-9]+_\.', '.', src)
                    
                    if src.startswith('/'):
                        src = base_url + src
                    elif not src.startswith('http'):
                        src = f"{base_url}/{src.lstrip('/')}"
                    
                    if src not in clean_imgs and len(clean_imgs) < 8:
                        clean_imgs.append(src)
                
                if title and len(clean_imgs) > 0:
                    return [{
                        "id": 1,
                        "title": title,
                        "images": clean_imgs,
                        "original_price": price * 10,
                        "selling_price": price,
                        "discount": "",
                        "specs": {},
                        "about": []
                    }]
        except Exception as e:
            print(f"[Scraper] Single product scraping failed: {e}")
        
    # 3. Try scraping HTML product cards
    try:
        print(f"[Scraper] Fetching HTML listing from {target_url}")
        r = requests.get(target_url, headers=headers, timeout=10)
        if r.status_code != 200:
            raise Exception(f"HTTP {r.status_code}")
            
        soup = BeautifulSoup(r.text, 'html.parser')
        products = []
        
        # Look for cards
        cards = soup.find_all(class_=re.compile(r'product-card|product_card|card|item|prod'))
        if not cards:
            cards = [a for a in soup.find_all('a') if a.find('img')]
            
        for idx, card in enumerate(cards):
            title_el = card.find(class_=re.compile(r'title|name|header')) or card.find('div', style=re.compile(r'font-weight')) or card.find('h3') or card.find('p')
            img_el = card.find('img')
            price_el = card.find(class_=re.compile(r'price|selling|price-row')) or card.find('b') or card.find('span')
            
            # Find detail link href if any
            detail_link = None
            if card.name == 'a' and card.get('href'):
                detail_link = card.get('href')
            else:
                a_el = card.find('a')
                if a_el and a_el.get('href'):
                    detail_link = a_el.get('href')
            
            if title_el and img_el:
                title = title_el.get_text().strip()
                if len(title) < 5:
                    continue
                img_src = img_el.get('src') or img_el.get('data-src')
                if img_src and not is_valid_img_url(img_src):
                    img_src = None
                
                if img_src:
                    if img_src.startswith('/'):
                        img_src = base_url + img_src
                    elif not img_src.startswith('http'):
                        img_src = f"{base_url}/{img_src.lstrip('/')}"
                    
                price = 299
                if price_el:
                    price_text = re.sub(r'[^\d]', '', price_el.get_text())
                    if price_text:
                        price = int(price_text)
                
                products.append({
                    "id": len(products) + 1,
                    "title": title,
                    "images": [img_src] if img_src else [],
                    "original_price": price * 10,
                    "selling_price": price,
                    "discount": "",
                    "specs": {},
                    "about": [],
                    "_detail_link": detail_link
                })
        
        # Parallel fetch details pages for slideshow images
        if len(products) > 0:
            print(f"[Scraper] Extracted {len(products)} listing cards. Enriching with slideshow images...")
            
            # Limit parallel fetching to top 16 products to prevent rate limits / slowness
            enrich_list = products[:16]
            
            def fetch_detail_images(prod):
                detail_href = prod.get('_detail_link')
                if not detail_href:
                    return prod
                
                # Resolve full URL
                detail_url = urllib.parse.urljoin(target_url, detail_href)
                try:
                    res = requests.get(detail_url, headers=headers, timeout=3)
                    if res.status_code == 200:
                        detail_soup = BeautifulSoup(res.text, 'html.parser')
                        detail_imgs = []
                        
                        # Check sliders/carousels/thumbs
                        slider_containers = detail_soup.find_all(class_=re.compile(r'carousel|slide|gallery|photo|thumb|swiper|detail-img'))
                        for container in slider_containers:
                            for img in container.find_all('img'):
                                src = img.get('src') or img.get('data-src') or img.get('data-lazy')
                                if src and is_valid_img_url(src):
                                    detail_imgs.append(src)
                        
                        # Fallback: get any non-logo/non-icon images
                        if not detail_imgs:
                            for img in detail_soup.find_all('img'):
                                src = img.get('src') or img.get('data-src')
                                if src and is_valid_img_url(src):
                                    if not any(x in src.lower() for x in ['logo', 'icon', 'badge', 'banner', 'trust', 'secure']):
                                        detail_imgs.append(src)
                        
                        # Clean and deduplicate URLs
                        clean_imgs = []
                        # Put primary image first
                        if prod['images']:
                            clean_imgs.extend(prod['images'])
                            
                        for src in detail_imgs:
                            if not is_valid_img_url(src):
                                continue
                            if src.startswith('/'):
                                src = base_url + src
                            elif not src.startswith('http'):
                                src = f"{base_url}/{src.lstrip('/')}"
                            
                            if src not in clean_imgs and len(clean_imgs) < 6:
                                clean_imgs.append(src)
                        
                        if len(clean_imgs) > 0:
                            prod['images'] = clean_imgs
                except Exception as e:
                    print(f"[Scraper] Failed to fetch subpage detail images from {detail_url}: {e}")
                return prod
            
            with ThreadPoolExecutor(max_workers=8) as executor:
                enriched_products = list(executor.map(fetch_detail_images, enrich_list))
                
            # Combine back
            products = enriched_products + products[16:]
            
            # Clean temporary helper keys
            for prod in products:
                prod.pop('_detail_link', None)
                
            print(f"[Scraper] Scraped {len(products)} products from HTML DOM with slideshow image enrichment.")
            return products
            
    except Exception as e:
        print(f"[Scraper] HTML DOM scraping failed: {e}")
        
    # 4. Fallback
    print("[Scraper] Falling back to standard catalog...")
    return get_fallback_catalog()


def parse_cookies(handler):
    cookie_header = handler.headers.get('Cookie', '')
    cookies = {}
    for cookie in cookie_header.split(';'):
        parts = cookie.strip().split('=', 1)
        if len(parts) == 2:
            cookies[parts[0]] = parts[1]
    return cookies

def is_authenticated(handler):
    cookies = parse_cookies(handler)
    session_id = cookies.get('session_id', '')
    # Prime admin is always authenticated
    if session_id == 'prime_authenticated':
        return True
    # Legacy admin session (backward compat)
    if session_id == 'admin_authenticated':
        return True
    # User session: user_{username}_{store}
    if session_id.startswith('user_'):
        return True
    return False

def is_prime_authenticated(handler):
    cookies = parse_cookies(handler)
    return cookies.get('session_id') == 'prime_authenticated'

def get_session_store(handler):
    """Extract the store name from the user's session cookie."""
    cookies = parse_cookies(handler)
    session_id = cookies.get('session_id', '')
    if session_id.startswith('user_'):
        # Format: user_{username}_{store}
        parts = session_id.split('_', 2)
        if len(parts) >= 3:
            return parts[2]
    return ''

def list_all_catalogs():
    catalogs = ["products.json"]
    if os.path.exists('catalogs'):
        for root, dirs, files in os.walk('catalogs'):
            for file in files:
                if file.endswith('.json'):
                    rel_dir = os.path.relpath(root, '.')
                    full_path = os.path.join(rel_dir, file).replace('\\', '/')
                    catalogs.append(full_path)
    return catalogs

def get_store_paths(handler):
    parsed_url = urllib.parse.urlparse(handler.path)
    query_params = urllib.parse.parse_qs(parsed_url.query)
    store_list = query_params.get('store')
    store_name = store_list[0].strip() if (store_list and store_list[0].strip()) else ''
    
    # Sanitize store name to prevent directory traversal
    if store_name:
        store_name = re.sub(r'[^a-zA-Z0-9_\-]', '', store_name)
    
    # If no ?store= param, try to get from session cookie
    if not store_name:
        store_name = get_session_store(handler)
        
    if store_name:
        store_dir = f"catalogs/{store_name}"
        return {
            "store": store_name,
            "config": f"{store_dir}/config.json",
            "orders": f"{store_dir}/orders.json",
            "products": f"{store_dir}/products.json"
        }
    else:
        return {
            "store": "",
            "config": "config.json",
            "orders": "orders.json",
            "products": "products.json"
        }

def enrich_product_images(products):
    """For each product, search for additional images from Amazon/web sources."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    def enrich_single(product):
        title = product.get('title', '')
        if not title:
            return product
        
        existing_images = product.get('images', [])
        if len(existing_images) >= 6:
            return product  # Already has enough
        
        search_query = title[:80].replace(' ', '+')
        new_images = list(existing_images)  # copy
        
        # Try Amazon search
        try:
            amazon_url = f"https://www.amazon.in/s?k={search_query}"
            r = requests.get(amazon_url, headers=headers, timeout=8)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, 'html.parser')
                # Find product result images
                for img in soup.find_all('img', class_=re.compile(r's-image')):
                    src = img.get('src', '')
                    if src and is_valid_img_url(src) and src not in new_images:
                        # Convert to high-res
                        src = re.sub(r'\._[A-Z0-9,_]+_\.', '.', src)
                        if src not in new_images:
                            new_images.append(src)
                        if len(new_images) >= 6:
                            break
        except Exception as e:
            print(f"[Enrich] Amazon search failed for '{title[:30]}': {e}")
        
        # Try Flipkart search as backup
        if len(new_images) < 4:
            try:
                fk_url = f"https://www.flipkart.com/search?q={search_query}"
                r = requests.get(fk_url, headers=headers, timeout=8)
                if r.status_code == 200:
                    soup = BeautifulSoup(r.text, 'html.parser')
                    for img in soup.find_all('img'):
                        src = img.get('src', '')
                        if src and is_valid_img_url(src) and 'rukminim' in src and src not in new_images:
                            # Upgrade to higher res
                            src = src.replace('/128/128/', '/612/612/').replace('/200/200/', '/612/612/')
                            if src not in new_images:
                                new_images.append(src)
                            if len(new_images) >= 6:
                                break
            except Exception as e:
                print(f"[Enrich] Flipkart search failed for '{title[:30]}': {e}")
        
        product['images'] = new_images[:8]  # cap at 8
        return product
    
    with ThreadPoolExecutor(max_workers=4) as executor:
        enriched = list(executor.map(enrich_single, products))
    return enriched

class CustomRouter(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    
    def send_json(self, code, data, extra_headers=None):
        """Helper to send a JSON response with proper headers."""
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Connection', 'close')
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)
    
    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        query = parsed_url.query
        query_params = urllib.parse.parse_qs(parsed_url.query)
        
        # Route: / (root) -> if ?store= param exists, serve store index, else serve landing page
        if path == '/' or path == '':
            store_param = query_params.get('store', [''])[0].strip()
            if store_param:
                # Serve store's index page
                self.path = f"/store.html?{query}" if query else "/store.html"
                return super().do_GET()
            else:
                # Serve main landing page
                self.path = "/landing.html"
                return super().do_GET()
        
        # Route: /prime -> Prime Panel (god mode)
        elif path == '/prime' or path == '/prime/' or path == '/prime.html':
            self.path = "/prime.html"
            if query:
                self.path += f"?{query}"
            return super().do_GET()
        
        # Route: /admin -> Redirect to login.html if not authenticated
        elif path == '/admin' or path == '/admin/' or path == '/admin.html':
            if not is_authenticated(self):
                self.send_response(302)
                self.send_header('Location', '/login.html')
                self.end_headers()
                return
            self.path = "/admin.html"
            if query:
                self.path += f"?{query}"
            print(f"[Route] Redirected to {self.path}")
            return super().do_GET()
            
        # Route: /login -> /login.html
        elif path == '/login' or path == '/login/':
            self.path = "/login.html"
            if query:
                self.path += f"?{query}"
            return super().do_GET()

        # Route: /product-details/:id -> /product_details.html?id=:id
        elif path.startswith('/product-details/'):
            m = re.match(r'^/product-details/(\d+)', path)
            if m:
                prod_id = m.group(1)
                new_query = f"id={prod_id}"
                if query:
                    new_query += f"&{query}"
                self.path = f"/product_details.html?{new_query}"
                print(f"[Route] Redirected {path} to {self.path}")
                
        # Route: /payment/:prices -> /payment.html?prices=:prices
        elif path.startswith('/payment/'):
            m = re.match(r'^/payment/([\d\.]+)', path)
            if m:
                prices = m.group(1)
                new_query = f"prices={prices}"
                if query:
                    new_query += f"&{query}"
                self.path = f"/payment.html?{new_query}"
                print(f"[Route] Redirected {path} to {self.path}")
                
        # Route: /address -> /address.html
        elif path == '/address' or path == '/address/':
            new_query = query
            self.path = f"/address.html"
            if new_query:
                self.path += f"?{new_query}"
            print(f"[Route] Redirected {path} to {self.path}")
            
        # Route: /ordersummdary -> /ordersummdary.html
        elif path == '/ordersummdary' or path == '/ordersummdary/':
            new_query = query
            self.path = f"/ordersummdary.html"
            if new_query:
                self.path += f"?{new_query}"
            print(f"[Route] Redirected {path} to {self.path}")
            
        # API Route: GET /products.json -> serve store products.json dynamically
        if path == '/products.json':
            paths = get_store_paths(self)
            products_file = paths["products"]
            if os.path.exists(products_file):
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                with open(products_file, 'r', encoding='utf-8') as f:
                    self.wfile.write(f.read().encode('utf-8'))
                return
            if os.path.exists('products.json'):
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                with open('products.json', 'r', encoding='utf-8') as f:
                    self.wfile.write(f.read().encode('utf-8'))
                return

        # API Route: GET /api/config -> Return config.json (Publicly accessible for storefront/checkout)
        elif path == '/api/config':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            paths = get_store_paths(self)
            config_file = paths["config"]
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    self.wfile.write(f.read().encode('utf-8'))
            else:
                self.wfile.write(b'{"upi_id": "merchant@ybl"}')
            return

        # API Route: GET /api/orders -> Return orders.json (Requires admin authentication)
        elif path == '/api/orders':
            if not is_authenticated(self):
                self.send_response(401)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Unauthorized"}')
                return
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            paths = get_store_paths(self)
            orders_file = paths["orders"]
            if os.path.exists(orders_file):
                with open(orders_file, 'r', encoding='utf-8') as f:
                    self.wfile.write(f.read().encode('utf-8'))
            else:
                self.wfile.write(b'[]')
            return

        # API Route: GET /api/catalogs -> Return list of all catalogs json paths (Requires admin authentication)
        elif path == '/api/catalogs':
            if not is_authenticated(self):
                self.send_response(401)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Unauthorized"}')
                return
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(list_all_catalogs()).encode('utf-8'))
            return

        # API Route: GET /api/stores -> Return list of all initialized stores (Requires admin authentication)
        elif path == '/api/stores':
            if not is_authenticated(self):
                self.send_response(401)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Unauthorized"}')
                return
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            stores = []
            if os.path.exists('catalogs'):
                for entry in os.scandir('catalogs'):
                    if entry.is_dir():
                        if os.path.exists(os.path.join(entry.path, 'products.json')):
                            stores.append(entry.name)
            self.wfile.write(json.dumps(stores).encode('utf-8'))
            return

        return super().do_GET()

    def do_POST(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        
        # Helper to read request body
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length) if content_length > 0 else b''
        
        # API Route: POST /api/prime-login -> Authenticate prime (god) admin
        if path == '/api/prime-login':
            try:
                payload = json.loads(post_data.decode('utf-8'))
                username = payload.get('username', '')
                password = payload.get('password', '')
                
                if username == PRIME_USERNAME and password == PRIME_PASSWORD:
                    self.send_json(200, {"status": "success", "message": "Prime Panel access granted"},
                        {"Set-Cookie": "session_id=prime_authenticated; Path=/; HttpOnly; SameSite=Lax"})
                else:
                    self.send_json(401, {"status": "error", "message": "Invalid Prime credentials"})
            except Exception as e:
                self.send_json(400, {"status": "error", "message": str(e)})
            return

        # API Route: POST /api/login -> Authenticate user session (checks users.json)
        elif path == '/api/login':
            try:
                payload = json.loads(post_data.decode('utf-8'))
                username = payload.get('username', '').strip()
                password = payload.get('password', '')
                
                user = find_user(username)
                if user and user.get('password_hash') == hash_password(password):
                    store = user.get('store', '')
                    session_val = f"user_{username}_{store}"
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json')
                    self.send_header('Set-Cookie', f'session_id={session_val}; Path=/; HttpOnly; SameSite=Lax')
                    self.end_headers()
                    self.wfile.write(json.dumps({
                        "status": "success",
                        "message": "Login successful",
                        "store": store,
                        "username": username
                    }).encode('utf-8'))
                else:
                    self.send_response(401)
                    self.send_header('Content-Type', 'application/json')
                    self.end_headers()
                    self.wfile.write(b'{"status": "error", "message": "Invalid username or password"}')
            except Exception as e:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(f'{{"status": "error", "message": "{str(e)}"}}'.encode('utf-8'))
            return

        # ── Prime Panel CRUD APIs (require prime auth) ────────────────
        # GET-style via POST for consistency
        elif path == '/api/prime/users':
            if not is_prime_authenticated(self):
                self.send_response(401)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Prime auth required"}')
                return
            users = load_users()
            # Strip password hashes from response
            safe_users = []
            for u in users:
                safe_users.append({
                    "username": u.get('username'),
                    "store": u.get('store'),
                    "created_at": u.get('created_at', ''),
                    "display_name": u.get('display_name', u.get('username'))
                })
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(safe_users).encode('utf-8'))
            return

        elif path == '/api/prime/create-user':
            if not is_prime_authenticated(self):
                self.send_response(401)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Prime auth required"}')
                return
            try:
                payload = json.loads(post_data.decode('utf-8'))
                username = payload.get('username', '').strip().lower()
                password = payload.get('password', '')
                store_name = payload.get('store', '').strip()
                display_name = payload.get('display_name', username)
                
                if not username or not password or not store_name:
                    raise Exception("Username, password, and store name are required")
                
                # Validate
                if len(username) < 3:
                    raise Exception("Username must be at least 3 characters")
                if len(password) < 4:
                    raise Exception("Password must be at least 4 characters")
                
                # Sanitize store name
                store_name = re.sub(r'[^a-zA-Z0-9_\-]', '', store_name)
                if not store_name:
                    raise Exception("Invalid store name (use letters, numbers, underscores, hyphens)")
                
                # Check duplicates
                if find_user(username):
                    raise Exception(f"User '{username}' already exists")
                
                users = load_users()
                for u in users:
                    if u.get('store') == store_name:
                        raise Exception(f"Store '{store_name}' is already assigned to user '{u.get('username')}'")
                
                # Create user
                new_user = {
                    "username": username,
                    "password_hash": hash_password(password),
                    "store": store_name,
                    "display_name": display_name,
                    "created_at": time.strftime('%Y-%m-%d %H:%M:%S')
                }
                users.append(new_user)
                save_users(users)
                
                # Auto-create store directory
                store_dir = f"catalogs/{store_name}"
                os.makedirs(store_dir, exist_ok=True)
                
                # Copy default products or use fallback
                default_products = []
                if os.path.exists('products.json'):
                    with open('products.json', 'r', encoding='utf-8') as f:
                        default_products = json.load(f)
                else:
                    default_products = get_fallback_catalog()
                    
                with open(f"{store_dir}/products.json", 'w', encoding='utf-8') as f:
                    json.dump(default_products, f, indent=2, ensure_ascii=False)
                with open(f"{store_dir}/config.json", 'w', encoding='utf-8') as f:
                    json.dump({"upi_id": "merchant@ybl"}, f, indent=2, ensure_ascii=False)
                with open(f"{store_dir}/orders.json", 'w', encoding='utf-8') as f:
                    json.dump([], f, indent=2, ensure_ascii=False)
                
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    "status": "success",
                    "message": f"User '{username}' created with store '{store_name}'",
                    "storefront_url": f"/?store={store_name}",
                    "admin_url": f"/admin?store={store_name}"
                }).encode('utf-8'))
                print(f"[Prime] Created user '{username}' with store '{store_name}'")
            except Exception as e:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode('utf-8'))
            return

        elif path == '/api/prime/delete-user':
            if not is_prime_authenticated(self):
                self.send_response(401)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Prime auth required"}')
                return
            try:
                payload = json.loads(post_data.decode('utf-8'))
                username = payload.get('username', '').strip().lower()
                delete_store = payload.get('delete_store', False)
                
                if not username:
                    raise Exception("Username is required")
                
                users = load_users()
                found = None
                for u in users:
                    if u.get('username', '').lower() == username:
                        found = u
                        break
                
                if not found:
                    raise Exception(f"User '{username}' not found")
                
                users.remove(found)
                save_users(users)
                
                # Optionally delete store data
                if delete_store and found.get('store'):
                    import shutil
                    store_dir = f"catalogs/{found['store']}"
                    if os.path.exists(store_dir):
                        shutil.rmtree(store_dir)
                        print(f"[Prime] Deleted store directory: {store_dir}")
                
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    "status": "success",
                    "message": f"User '{username}' deleted"
                }).encode('utf-8'))
                print(f"[Prime] Deleted user '{username}'")
            except Exception as e:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode('utf-8'))
            return

        elif path == '/api/prime/update-user':
            if not is_prime_authenticated(self):
                self.send_response(401)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Prime auth required"}')
                return
            try:
                payload = json.loads(post_data.decode('utf-8'))
                username = payload.get('username', '').strip().lower()
                new_password = payload.get('new_password', '')
                new_display = payload.get('display_name', '')
                
                if not username:
                    raise Exception("Username is required")
                
                users = load_users()
                found = False
                for u in users:
                    if u.get('username', '').lower() == username:
                        if new_password:
                            u['password_hash'] = hash_password(new_password)
                        if new_display:
                            u['display_name'] = new_display
                        found = True
                        break
                
                if not found:
                    raise Exception(f"User '{username}' not found")
                
                save_users(users)
                
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"status": "success", "message": f"User '{username}' updated"}).encode('utf-8'))
            except Exception as e:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode('utf-8'))
            return

        elif path == '/api/prime/stats':
            if not is_prime_authenticated(self):
                self.send_response(401)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Prime auth required"}')
                return
            users = load_users()
            total_products = 0
            total_orders = 0
            for u in users:
                store = u.get('store', '')
                if store:
                    pf = f"catalogs/{store}/products.json"
                    of = f"catalogs/{store}/orders.json"
                    if os.path.exists(pf):
                        try:
                            with open(pf, 'r') as f:
                                total_products += len(json.load(f))
                        except: pass
                    if os.path.exists(of):
                        try:
                            with open(of, 'r') as f:
                                total_orders += len(json.load(f))
                        except: pass
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                "total_users": len(users),
                "total_products": total_products,
                "total_orders": total_orders
            }).encode('utf-8'))
            return

        # API Route: POST /api/enrich-images -> Enrich product images from Amazon/web
        elif path == '/api/enrich-images':
            if not is_prime_authenticated(self):
                self.send_response(401)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Prime auth required"}')
                return
            try:
                payload = json.loads(post_data.decode('utf-8'))
                target_file = payload.get('products_file', 'products.json')
                # Sanitize
                target_file = re.sub(r'\.\.[/\\]', '', target_file)
                target_file = target_file.lstrip('/\\')
                if not target_file:
                    target_file = 'products.json'
                
                if not os.path.exists(target_file):
                    raise Exception(f"File '{target_file}' not found")
                
                with open(target_file, 'r', encoding='utf-8') as f:
                    products = json.load(f)
                
                enriched = enrich_product_images(products)
                
                with open(target_file, 'w', encoding='utf-8') as f:
                    json.dump(enriched, f, indent=2, ensure_ascii=False)
                
                # Count how many got new images
                added_count = sum(1 for orig, enr in zip(products, enriched) if len(enr.get('images',[])) > len(orig.get('images',[])))
                
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    "status": "success",
                    "message": f"Enriched {added_count} products with new images",
                    "total_products": len(enriched)
                }).encode('utf-8'))
                print(f"[Prime] Image enrichment complete: {added_count}/{len(enriched)} products got new images")
            except Exception as e:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode('utf-8'))
            return

        # Endpoint: POST /save-products -> Save products list to path (Requires admin authentication)
        elif path == '/save-products':
            if not is_authenticated(self):
                self.send_response(401)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Unauthorized"}')
                return
            try:
                payload = json.loads(post_data.decode('utf-8'))
                
                catalog_path = "products.json"
                products_list = []
                if isinstance(payload, dict):
                    catalog_path = payload.get('catalog_path', 'products.json').strip()
                    products_list = payload.get('products', [])
                else:
                    products_list = payload
                
                # Prevent directory traversal
                catalog_path = re.sub(r'\.\.[/\\]', '', catalog_path)
                catalog_path = catalog_path.lstrip('/\\')
                if not catalog_path:
                    catalog_path = 'products.json'
                
                # Ensure parent directories exist
                dir_name = os.path.dirname(catalog_path)
                if dir_name:
                    os.makedirs(dir_name, exist_ok=True)
                
                with open(catalog_path, 'w', encoding='utf-8') as f:
                    json.dump(products_list, f, indent=2, ensure_ascii=False)
                
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "success", "message": "products saved"}')
                print(f"[API] Saved products successfully to {catalog_path}")
            except Exception as e:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(f'{{"status": "error", "message": "{str(e)}"}}'.encode('utf-8'))
                print(f"[API] Error saving products: {e}")
            return
            
        # Endpoint: POST /log -> Save client log for debugging
        elif path == '/log':
            try:
                log_text = post_data.decode('utf-8')
                with open('client_logs.txt', 'a', encoding='utf-8') as f:
                    f.write(log_text + '\n')
                self.send_response(200)
                self.end_headers()
            except Exception as e:
                self.send_response(400)
                self.end_headers()
            return

        # Endpoint: POST /api/config -> Update UPI ID (Requires admin authentication)
        elif path == '/api/config':
            if not is_authenticated(self):
                self.send_response(401)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Unauthorized"}')
                return
            try:
                config_data = json.loads(post_data.decode('utf-8'))
                paths = get_store_paths(self)
                config_file = paths["config"]
                os.makedirs(os.path.dirname(config_file), exist_ok=True)
                with open(config_file, 'w', encoding='utf-8') as f:
                    json.dump(config_data, f, indent=2, ensure_ascii=False)
                
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "success", "message": "config.json updated"}')
                print(f"[API] Updated config successfully: {config_file}")
            except Exception as e:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(f'{{"status": "error", "message": "{str(e)}"}}'.encode('utf-8'))
            return

        # Endpoint: POST /api/orders -> Append orders (Publicly accessible for storefront checkouts)
        elif path == '/api/orders':
            try:
                payload = json.loads(post_data.decode('utf-8'))
                paths = get_store_paths(self)
                orders_file = paths["orders"]
                os.makedirs(os.path.dirname(orders_file), exist_ok=True)
                
                orders = []
                if isinstance(payload, list):
                    # Overwrite orders log (requires authentication!)
                    if not is_authenticated(self):
                        self.send_response(401)
                        self.send_header('Content-Type', 'application/json')
                        self.end_headers()
                        self.wfile.write(b'{"status": "error", "message": "Unauthorized"}')
                        return
                    orders = payload
                else:
                    # Append single order (customer checkout, public)
                    if os.path.exists(orders_file):
                        try:
                            with open(orders_file, 'r', encoding='utf-8') as f:
                                orders = json.loads(f.read())
                        except:
                            pass
                    orders.append(payload)
                
                with open(orders_file, 'w', encoding='utf-8') as f:
                    json.dump(orders, f, indent=2, ensure_ascii=False)
                
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "success", "message": "orders updated"}')
                print(f"[API] Orders updated successfully: {orders_file}")
            except Exception as e:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(f'{{"status": "error", "message": "{str(e)}"}}'.encode('utf-8'))
            return

        # Endpoint: POST /api/scrape -> Scrape products from a target URL (Requires admin authentication)
        elif path == '/api/scrape':
            if not is_authenticated(self):
                self.send_response(401)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Unauthorized"}')
                return
            try:
                payload = json.loads(post_data.decode('utf-8'))
                target_url = payload.get('url', '').strip()
                if not target_url:
                    raise Exception("Target URL is required")
                
                scraped_products = scrape_url(target_url)
                
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    "status": "success",
                    "products": scraped_products
                }, ensure_ascii=False).encode('utf-8'))
                print(f"[API] Scraped {len(scraped_products)} products successfully")
            except Exception as e:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    "status": "error",
                    "message": str(e)
                }).encode('utf-8'))
                print(f"[API] Scrape error: {e}")
            return

        # Endpoint: POST /api/create-store -> Copy original catalog and initialize directories for a new store (Requires admin authentication)
        elif path == '/api/create-store':
            if not is_authenticated(self):
                self.send_response(401)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Unauthorized"}')
                return
            try:
                payload = json.loads(post_data.decode('utf-8'))
                store_name = payload.get('store', '').strip()
                if not store_name:
                    raise Exception("Store name is required")
                
                # Sanitize store name
                store_name = re.sub(r'[^a-zA-Z0-9_\-]', '', store_name)
                if not store_name:
                    raise Exception("Invalid store name")
                
                store_dir = f"catalogs/{store_name}"
                os.makedirs(store_dir, exist_ok=True)
                
                # Copy original products.json as starter products
                default_products = []
                if os.path.exists('products.json'):
                    with open('products.json', 'r', encoding='utf-8') as f:
                        default_products = json.load(f)
                else:
                    default_products = get_fallback_catalog()
                    
                with open(f"{store_dir}/products.json", 'w', encoding='utf-8') as f:
                    json.dump(default_products, f, indent=2, ensure_ascii=False)
                
                # Create default config.json
                with open(f"{store_dir}/config.json", 'w', encoding='utf-8') as f:
                    json.dump({"upi_id": "merchant@ybl"}, f, indent=2, ensure_ascii=False)
                    
                # Create empty orders.json
                with open(f"{store_dir}/orders.json", 'w', encoding='utf-8') as f:
                    json.dump([], f, indent=2, ensure_ascii=False)
                
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    "status": "success",
                    "message": f"Store {store_name} initialized successfully",
                    "storefront_url": f"/?store={store_name}"
                }).encode('utf-8'))
                print(f"[API] Initialized new store: {store_name}")
            except Exception as e:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    "status": "error",
                    "message": str(e)
                }).encode('utf-8'))
            return

        self.send_response(404)
        self.end_headers()

if __name__ == '__main__':
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("", PORT), CustomRouter) as httpd:
        print(f"Server running at http://localhost:{PORT}/")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down server...")
            httpd.server_close()
