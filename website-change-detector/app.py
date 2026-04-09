import os
import hashlib
import difflib
import logging
import json
from datetime import datetime
from urllib.parse import urlparse
from flask import Flask, render_template, request, jsonify
from bs4 import BeautifulSoup
import boto3
from botocore.exceptions import ClientError
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import time
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'default-secret-key')

# Setup basic logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# AWS Configuration from environment variables
AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
S3_BUCKET_NAME = os.getenv('S3_BUCKET_NAME')

# SES Configuration
SES_SENDER_EMAIL = os.getenv('SES_SENDER_EMAIL')

HISTORY_FILE = 'history.json'

try:
    s3_client = boto3.client('s3', region_name=AWS_REGION)
except Exception as e:
    logging.warning(f"AWS clients could not be initialized properly. Error: {e}")
    s3_client = None

# --- HISTORY MANAGEMENT ---
def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_history(history_data):
    with open(HISTORY_FILE, 'w') as f:
        json.dump(history_data, f, indent=4)

def append_to_history(url, status):
    hist = load_history()
    if url not in hist:
        hist[url] = []
    
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    hist[url].insert(0, {"time": timestamp, "status": status})
    
    # Cap history to 50 items per URL to prevent bloating
    if len(hist[url]) > 50:
        hist[url] = hist[url][:50]
        
    save_history(hist)
    return hist[url]

# --- UTILITIES ---
def get_text_from_url(url):
    driver = None
    try:
        chrome_options = Options()
        chrome_options.add_argument("--headless")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        
        # Suppress webdriver manager logs
        os.environ['WDM_LOG'] = '0'
        
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        
        driver.set_page_load_timeout(30)
        driver.get(url)
        time.sleep(4) # Wait for Dynamic JS elements to render on the page
        
        html = driver.page_source
        soup = BeautifulSoup(html, 'html.parser')
        
        # Rigorous Cleaning: Remove scripts, styles, noscripts, tags
        for script in soup(["script", "style", "noscript", "meta", "link", "svg"]):
            script.extract()
            
        text = soup.get_text(separator=' ')
        
        # Deep normalize whitespace to prevent false positive DOM reflow detections
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        return '\n'.join(chunk for chunk in chunks if chunk)
        
    except Exception as e:
        logging.error(f"Error fetching {url}: {e}")
        return None
    finally:
        if driver:
            driver.quit()

def generate_hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def get_S3_data(s3_key):
    if not s3_client or not S3_BUCKET_NAME: return None
    try:
        response = s3_client.get_object(Bucket=S3_BUCKET_NAME, Key=s3_key)
        return response['Body'].read().decode('utf-8')
    except ClientError:
        return None

def save_to_S3(s3_key, content):
    if not s3_client or not S3_BUCKET_NAME: return False
    try:
        s3_client.put_object(Bucket=S3_BUCKET_NAME, Key=s3_key, Body=content.encode('utf-8'))
        return True
    except ClientError: return False

def send_ses_alert(recipient_email, url):
    if not SES_SENDER_EMAIL or not recipient_email:
        logging.info("SES sender or recipient not provided. Skipping email.")
        return

    try:
        ses_client = boto3.client('ses', region_name=AWS_REGION)
        ses_client.send_email(
            Source=SES_SENDER_EMAIL,
            Destination={
                'ToAddresses': [recipient_email]
            },
            Message={
                'Subject': {
                    'Data': f"Change Detected: {url}"
                },
                'Body': {
                    'Text': {
                        'Data': f"The website you are monitoring has changed!\n\nLink: {url}"
                    }
                }
            }
        )
        logging.info("SES email alert sent successfully.")
    except Exception as e:
        logging.error(f"Failed to send email via SES: {e}")

# --- ROUTES ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/check', methods=['POST'])
def check_website():
    data = request.json
    url = data.get('url')
    email = data.get('email')
    
    if not url: return jsonify({"error": "URL is required"}), 400
    
    parsed = urlparse(url)
    if not parsed.scheme: url = "http://" + url
        
    domain_key = parsed.netloc + parsed.path.replace('/', '_')
    if not domain_key: domain_key = "default"
    s3_key = f"websites/{domain_key}.txt"

    response_data = {
        "url": url,
        "last_checked": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    new_text = get_text_from_url(url)
    
    if new_text is None:
        return jsonify({"error": "Failed to fetch website content. Invalid URL or forbidden access."}), 400

    new_hash = generate_hash(new_text)
    old_text = get_S3_data(s3_key)

    if old_text is None:
        save_to_S3(s3_key, new_text)
        response_data['status'] = "No Previous Data"
        response_data['message'] = "First check complete. Baseline saved to S3."
        response_data['diff'] = []
        response_data['history'] = append_to_history(url, "Baseline Saved")
        return jsonify(response_data)
        
    old_hash = generate_hash(old_text)
    
    if old_hash == new_hash:
        response_data['status'] = "No Change"
        response_data['message'] = "Matches S3 baseline."
        response_data['diff'] = []
        response_data['history'] = append_to_history(url, "No Change")
    else:
        response_data['status'] = "Changed"
        response_data['message'] = "Modifications detected!"
        
        diff = list(difflib.unified_diff(old_text.splitlines(), new_text.splitlines(), n=3))
        clean_diff = [l for l in diff if not l.startswith('+++') and not l.startswith('---') and not l.startswith('@@') and (l.startswith('+') or l.startswith('-'))]
        response_data['diff'] = clean_diff
        
        save_to_S3(s3_key, new_text)
        response_data['history'] = append_to_history(url, "Changed")
        
        if email:
            send_ses_alert(email, url)

    return jsonify(response_data)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
