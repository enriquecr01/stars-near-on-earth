import json
import logging
import time
import warnings
from concurrent.futures import ThreadPoolExecutor

from bs4 import BeautifulSoup
from bs4 import MarkupResemblesLocatorWarning

from format_table_row import formatStar, formatSystem, getImages, formatStarFiveTds, formatStarSixTds, formatStarSevenTds, formatStarNineTds
from wikipedia_client import MAX_PARALLEL_REQUESTS, WikipediaClient, WikipediaError

logger = logging.getLogger(__name__)

URL = "https://en.wikipedia.org/wiki/List_of_nearest_stars"
MAX_SCRAPE_SECONDS = 90
IMAGES_FRESH_SECONDS = 24 * 60 * 60

# Images of each star page: link -> (time of the download, images).
# After a partial scrape, only the missing pages are requested again.
savedImages = {}

warnings.filterwarnings("ignore", category=MarkupResemblesLocatorWarning)


def scrapeStars():
    """Scrape the table and the images of each star.

    Returns (json text, complete). `complete` is False when the images of
    some page are missing or old.
    """
    client = WikipediaClient(MAX_SCRAPE_SECONDS)
    page = client.get(URL)
    soup = BeautifulSoup(page.text, "html.parser")

    table = soup.find_all('table', class_='wikitable')[1]
    systems = processAllTrs(table.find_all('tr'))
    failed = addImages(systems, client)

    logger.info("Scraped %s systems, %s pages failed", len(systems), failed)
    return json.dumps(systems), failed == 0


def addImages(systems, client):
    """Replace the page link of each star with its images. Returns the failures."""
    stars = [star for system in systems for star in system["stars"] if "link" in star]
    links = list(dict.fromkeys(star["link"] for star in stars))

    with ThreadPoolExecutor(MAX_PARALLEL_REQUESTS) as pool:
        updated = list(pool.map(lambda link: updateImages(link, client), links))

    for star in stars:
        star["images"] = savedImages.get(star.pop("link"), (0, []))[1]

    return updated.count(False)


def updateImages(link, client):
    """Download the images of a page. On failure the previous images stay."""
    saved = savedImages.get(link)
    if saved and time.monotonic() - saved[0] < IMAGES_FRESH_SECONDS:
        return True

    try:
        images = getImages(client.get(link).content)
    except WikipediaError:
        return False

    savedImages[link] = (time.monotonic(), images)
    return True


def processAllTrs(trs):
    # Formatting objects
    systemsFormatted = []
    
    # Common columns with the stars
    distance = 0
    constellation = ''
    coordinates = ''
    parallax = ''
    notes = ''
    
    for tr in trs:
        tds = tr.find_all('td')

        # Guard against table rows that don't include a system/star header yet.
        # Some rows in the Wikipedia table only contain extra star info, so we
        # need a placeholder entry to append to.
        if len(tds) in (5, 6, 7, 9) and not systemsFormatted:
            systemsFormatted.append({"systemName": "N/A", "stars": []})
        
        if len(tds) == 10:
            star = processSingleStar(tds)
            systemsFormatted.append(star)
            
        if len(tds) == 11:
            system = processSystemWithStars(tds)
            systemsFormatted.append(system)
            distance = system['stars'][0]["distance"]
            constellation = system['stars'][0]['constellation']
            coordinates = system['stars'][0]['coordinates']
            parallax = system['stars'][0]['stellarParallax']
            notes = system['stars'][0]['notes']
                    
        if len(tds) == 5:
            star = processStarWithFiveTds(tds)
            star['distance'] = distance
            star['constellation'] = constellation
            star['coordinates'] = coordinates
            star['stellarParallax'] = parallax
            star['notes'] = notes
            index = 0 if len(systemsFormatted) - 1 == -1 else len(systemsFormatted) - 1
            systemsFormatted[index]['stars'].append(star)
            
        if len(tds) == 6:
            star = processStarWithSixTds(tds)
            star['distance'] = distance
            star['constellation'] = constellation
            star['stellarParallax'] = parallax
            index = 0 if len(systemsFormatted) - 1 == -1 else len(systemsFormatted) - 1
            systemsFormatted[index]['stars'].append(star)
            
            
        if len(tds) == 7:
            star = processStarWithSevenTds(tds)
            star['distance'] = distance
            star['constellation'] = constellation
            star['stellarParallax'] = parallax
            index = 0 if len(systemsFormatted) - 1 == -1 else len(systemsFormatted) - 1
            systemsFormatted[index]['stars'].append(star)
            
            
            
        if len(tds) == 9:
            hasConstellation = False

            for td in tds:        
                if td.attrs.get("style"):
                    if td.attrs["style"] == "background-color: pink":
                        hasConstellation = True

            
            if hasConstellation: 
                star = processSingleStar(tds)
                systemsFormatted.append(star)
            else:
                star = processStarWithNineTds(tds)
                star['distance'] = distance
                star['stellarParallax'] = parallax
                index = 0 if len(systemsFormatted) - 1 == -1 else len(systemsFormatted) - 1
                systemsFormatted[index]['stars'].append(star)    
                
    
    return systemsFormatted
    
def processSingleStar(tds): 
    systemObject = { "systemName": "N/A"  }
    starObject = {}
    starsArray = []
    for td in enumerate(tds):
        propertyKey, objectFormatted, link = formatStar(td)
        if link is not None:
            starObject['link'] = link
        starObject[propertyKey] = objectFormatted
    
    starsArray.append(starObject)
    systemObject["stars"] = starsArray
    return systemObject

def processSystemWithStars(tds): 
    systemObject = {}
    starObject = {}
    starsArray = []
    
    for td in enumerate(tds):
        propertyKey, objectFormatted = formatSystem(td)
        if propertyKey == "systemName":
            systemObject[propertyKey] = objectFormatted
        else:
            starObject[propertyKey] = objectFormatted
            
            
    starLink = tds[1].find_all("a")
    hrefs = starLink
        
    if len(starLink) == 0:
        hrefs = tds[0].find_all("a")
            
    href = hrefs[0].attrs["href"]
    starObject['link'] = href if href.startswith("http") else "https://en.wikipedia.org" + href
    
    starsArray.append(starObject)
    systemObject["stars"] = starsArray
    return systemObject


def processStarWithFiveTds(tds):
    starObject = {}
    
    for td in enumerate(tds):
        propertyKey, objectFormatted = formatStarFiveTds(td)
        starObject[propertyKey] = objectFormatted
            
    return starObject

def processStarWithSixTds(tds):
    starObject = {}
    
    for td in enumerate(tds):
        propertyKey, objectFormatted = formatStarSixTds(td)
        starObject[propertyKey] = objectFormatted
            
    return starObject


def processStarWithSevenTds(tds):
    starObject = {}
    
    for td in enumerate(tds):
        propertyKey, objectFormatted = formatStarSevenTds(td)
        starObject[propertyKey] = objectFormatted
            
    return starObject

def processStarWithNineTds(tds):
    starObject = {}
    for td in enumerate(tds):

        propertyKey, objectFormatted = formatStarNineTds(td)
        starObject[propertyKey] = objectFormatted
            
    return starObject