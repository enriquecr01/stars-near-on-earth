# Stars Near Earth - Back End

## Project Objective

Stars Near Earth was made in order to put the Web Scraping technique into practice. The main table of [this page](https://en.wikipedia.org/wiki/List_of_nearest_stars_and_brown_dwarfs) on Wikipedia is scraped and processed to give it a format and obtain the images of each star.
This repository is related to the scrap the information and return a API.
![Selection Menu](https://enriquechavezr.com/wp-content/uploads/2023/12/Stars_Near_Earth_1.png)

## Features

- beautiful soup is used to do the data extraction.
- Requests to Wikipedia follow the [Wikimedia robot policy](https://wikitech.wikimedia.org/wiki/Robot_policy): 3 parallel requests, 4 per second, and a pause when Wikipedia asks for it.
- The result is saved in memory for 24 hours, because a full scrape takes about 30 seconds. If some pages fail, only those pages are requested again after 30 minutes.

![Showing the image of the star obtained by Wikipedia.](https://enriquechavezr.com/wp-content/uploads/2023/12/Stars_Near_Earth_4.png)

## Installation

Requirements: **Python 3.12** (matches the version used in the `Dockerfile`). Some pinned dependencies (e.g. `PyYAML==6.0.1`) don't ship prebuilt wheels for newer Python versions, so using 3.12 avoids needing a C++ compiler.

1. Clone the repository and move into it.
2. Create and activate a virtual environment:

   ```powershell
   py -3.12 -m venv venv
   venv\Scripts\activate
   ```

   ```bash
   python3.12 -m venv venv
   source venv/bin/activate
   ```

3. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

## Execution

Run the Flask development server:

```bash
python app.py
```

This starts the API on `http://127.0.0.1:5000` in debug mode.

Available endpoints:

- `GET /` — health check, returns `Hello World`.
- `GET /getStars` — returns the processed star data. The first call after a start waits for the scrape. Returns 503 if Wikipedia cannot be scraped.

To run it the way production does (via Gunicorn):

```bash
gunicorn app:app --workers 1 --threads 8
```
