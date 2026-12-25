import logging

from flask import Flask
from flask_cors import CORS

from stars_cache import StarsCache
from web_scraping import scrapeStars

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

starsCache = StarsCache(scrapeStars)

app = Flask(__name__)

CORS(app, origins=['http://localhost:5173', 'https://enriquechavezr.com/*', 'https://stars-near-earth.enriquechavezr.com/*'])

@app.route('/')
def index():
    return 'Hello World'

@app.route('/<name>')
def print_name(name):
    return 'Welcome, {}'.format(name)

@app.route('/getStars')
def getStars():
    try:
        return starsCache.get()
    except Exception:
        logger.exception("Could not scrape the stars")
        return {"error": "Could not scrape the stars from Wikipedia"}, 503

if __name__ == '__main__':
    app.run(debug=True)