import logging
import time
from scraper import DelhiHCScraper

# Setup basic logging for the batch runner
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def load_advocates():
    """
    Returns a list of dictionaries with advocate names and case years.
    You can later replace this with logic to read from CSV, JSON, or a text file.
    """
    return [
        {"name": "ankur singhal", "year": "2025"},
        {"name": "ankur singhal", "year": "2024"},
        # Add more lawyers here to run a batch
    ]

def main():
    advocates = load_advocates()
    scraper = DelhiHCScraper()
    
    logging.info(f"Starting batch scrape for {len(advocates)} advocates...")
    
    for idx, adv in enumerate(advocates):
        name = adv["name"]
        year = adv["year"]
        
        logging.info(f"\n[{idx+1}/{len(advocates)}] ---> Processing Advocate: {name} | Year: {year} <---")
        
        # Run the scraper for the specific advocate
        scraper.run(name, year)
        
        # Friendly delay between requests to avoid overwhelming the server
        if idx < len(advocates) - 1:
            logging.info("Sleeping for 5 seconds before next advocate scrape...\n")
            time.sleep(5)
            
    logging.info("Batch processing complete! Check legal_data.db for all extracted records.")

if __name__ == "__main__":
    main()
