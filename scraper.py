import requests
import re
import urllib3
import json
import io
import logging
from pypdf import PdfReader
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from database import DatabaseManager

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


class DocumentExtractor:
    def __init__(self, session):
        self.session = session
        self.timeout = 30

    def extract_from_html(self, link_type_re, ctype_html):
        match = re.search(link_type_re, ctype_html)
        documents = []
        if not match:
            return documents
            
        url = match.group(1)
        try:
            r = self.session.get(url, headers={'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json, text/javascript, */*; q=0.01'}, verify=False, timeout=self.timeout)
            if r.status_code != 200:
                logging.warning(f"Failed to fetch document metadata from {url}. Status: {r.status_code}")
                return documents
                
            try:
                doc_data = r.json().get('data', [])
            except json.JSONDecodeError:
                logging.warning(f"Invalid JSON returned for {url}")
                return documents

            for d in doc_data:
                link_html = d.get('case_no_order_link', '')
                if not link_html:
                    link_html = str(d)

                pdf_match = re.search(r"href=['\"](.*?)['\"]", link_html)
                if pdf_match:
                    pdf_url = pdf_match.group(1)
                    pdf_text = self._download_and_parse_pdf(pdf_url)
                    documents.append({
                        "url": pdf_url,
                        "text": pdf_text
                    })
        except Exception as e:
            logging.error(f"Error fetching documents from link {url}: {e}")
        
        return documents

    def _download_and_parse_pdf(self, pdf_url):
        try:
            pdf_resp = self.session.get(pdf_url, verify=False, timeout=self.timeout)
            if pdf_resp.status_code == 200:
                pdf_file = io.BytesIO(pdf_resp.content)
                reader = PdfReader(pdf_file)
                text_pages = [page.extract_text() or "" for page in reader.pages]
                return "\n".join(text_pages).strip()
            else:
                return f"Failed to download PDF, status code {pdf_resp.status_code}"
        except Exception as e:
            return f"Error extracting text: {e}"


class DelhiHCScraper:
    def __init__(self):
        self.url_main = 'https://delhihighcourt.nic.in/app/advocate-name-wise-status'
        self.url_captcha_gen = 'https://delhihighcourt.nic.in/app/generate-captcha'
        self.url_captcha_val = 'https://delhihighcourt.nic.in/app/validateCaptcha'
        
        self.session = self._create_robust_session()
        self.db = DatabaseManager()
        self.doc_extractor = DocumentExtractor(self.session)
        self.timeout = 30

    def _create_robust_session(self):
        session = requests.Session()
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/123.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8'
        })
        
        retries = Retry(total=3, backoff_factor=1, status_forcelist=[500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retries)
        session.mount('http://', adapter)
        session.mount('https://', adapter)
        
        return session

    def _get_csrf_token(self):
        logging.info("Loading initial page to get session cookies and token...")
        resp = self.session.get(self.url_main, verify=False, timeout=self.timeout)
        token_match = re.search(r'"_token":\s*"([^"]+)"', resp.text)
        if not token_match:
            raise ValueError("Could not find CSRF token in page.")
        token = token_match.group(1)
        logging.info(f"Found CSRF token")
        return token

    def _solve_captcha(self, token):
        logging.info("Fetching Captcha API to get plain-text captcha code...")
        resp = self.session.get(self.url_captcha_gen, verify=False, timeout=self.timeout)
        try:
            captcha_code = resp.json().get('captcha_code')
            if not captcha_code:
                raise ValueError("No captcha code in response")
        except json.JSONDecodeError:
            raise ValueError("Failed to decode captcha JSON")

        logging.info("Validating Captcha...")
        resp_val = self.session.post(self.url_captcha_val, data={
            '_token': token,
            'captchaInput': captcha_code
        }, headers={'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json, text/javascript, */*; q=0.01'}, verify=False, timeout=self.timeout)
        
        try:
            if not resp_val.json().get('success'):
                raise ValueError("Captcha validation failed")
            logging.info("Captcha validation successful")
        except json.JSONDecodeError:
            raise ValueError("Failed to decode validation response")

    def run(self, advocate_name, case_year):
        logging.info(f"Starting scrape for Advocate: '{advocate_name}', Year: '{case_year}'")
        try:
            token = self._get_csrf_token()
            self._solve_captcha(token)
            
            params = {
                'draw': 1,
                'columns[0][data]': 'DT_RowIndex',
                'columns[0][name]': 'DT_RowIndex',
                'columns[0][searchable]': 'true',
                'columns[0][orderable]': 'false',
                'columns[0][search][value]': '',
                'columns[0][search][regex]': 'false',
                'columns[1][data]': 'ctype',
                'columns[1][name]': 'ctype',
                'columns[1][searchable]': 'true',
                'columns[1][orderable]': 'true',
                'columns[1][search][value]': '',
                'columns[1][search][regex]': 'false',
                'columns[2][data]': 'pet',
                'columns[2][name]': 'pet',
                'columns[2][searchable]': 'true',
                'columns[2][orderable]': 'true',
                'columns[2][search][value]': '',
                'columns[2][search][regex]': 'false',
                'columns[3][data]': 'courtno',
                'columns[3][name]': 'courtno',
                'columns[3][searchable]': 'true',
                'columns[3][orderable]': 'true',
                'columns[3][search][value]': '',
                'columns[3][search][regex]': 'false',
                'start': 0,
                'length': 50,
                'search[value]': '',
                'search[regex]': 'false',
                'advocate_name': advocate_name,
                'case_year': case_year
            }
            
            resp = self.session.get(self.url_main, params=params, headers={'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json, text/javascript, */*; q=0.01'}, verify=False, timeout=self.timeout)
            results = resp.json()
            data = results.get('data', [])
            logging.info(f"Found {len(data)} records (Total records: {results.get('recordsTotal')})")
            
            # To store in JSON
            all_records = []
            
            for idx, row in enumerate(data):
                ctype = row.get('ctype', '')
                diary_no = str(row.get('diary_no', ''))
                
                # Fetch related documents
                orders_url_re = r"href=['\"]([^'\"]*?party-name-wise-status-details[^'\"]*?)['\"]"
                judgments_url_re = r"href=['\"]([^'\"]*?case-type-status-judgment[^'\"]*?)['\"]"
                
                row['order_pdfs'] = self.doc_extractor.extract_from_html(orders_url_re, ctype)
                row['judgment_pdfs'] = self.doc_extractor.extract_from_html(judgments_url_re, ctype)
                
                logging.info(f"Processed Record {idx+1}/{len(data)}: {len(row['order_pdfs'])} Orders, {len(row['judgment_pdfs'])} Judgments")
                
                # Database storage
                self.db.insert_case(row)
                
                for doc in row['order_pdfs']:
                    self.db.insert_document(diary_no, 'order', doc['url'], doc['text'])
                    
                for doc in row['judgment_pdfs']:
                    self.db.insert_document(diary_no, 'judgment', doc['url'], doc['text'])
                
                all_records.append(row)
                    
            # Dump to JSON backup using specialized name
            safe_name = str(advocate_name).replace(" ", "_")
            with open(f"results_{safe_name}_{case_year}.json", "w", encoding="utf-8") as f:
                json.dump(all_records, f, indent=4)
                
            logging.info("Scrape completed and data safely stored.")
            
        except Exception as e:
            logging.error(f"Scrape failed: {e}", exc_info=True)
