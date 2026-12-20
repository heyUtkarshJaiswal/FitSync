# FitSync

**Live demo:** https://fitsync-d2u8.onrender.com

Hosted on Render's free tier; the first request after inactivity may take a minute.

A brand-independent clothing size comparison prototype.

## Run locally
Python 3.10+ recommended.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000. Windows activation: `.venv\Scripts\activate`.

## How it works
Public HTML is parsed for JSON-LD Product metadata, Open Graph metadata and measurement tables. The browser stores body profiles and recent recommendations locally. The comparison engine uses body chart ranges or generic garment ease heuristics. Enter circumference, not flat-width measurements. Screenshot upload is a visual reference, not OCR.

## Limitations
Not all retailers expose product or chart data to public HTML. JavaScript-only charts, anti-bot systems, and authenticated pages are not supported. Product photos may fail due to retailer hotlink restrictions. No image-based physical measurement inference. Chart semantics and units require user verification. Recommendations are estimates, not guarantees.

Before public deployment: use a production WSGI server, rate limiting, retailer-approved APIs, and a network-isolated fetch service with DNS pinning/egress controls to prevent SSRF including DNS rebinding. Current URL validation is a basic local prototype safeguard, not a complete production defense. Respect retailer terms and access restrictions.

## Version 2
125 brand directory in SQLite; 12 body measurements; additional athletic fit preferences; exact-URL chart cache lookup and external size-guide search links. The chart table starts empty: no verified full charts were supplied. To populate it, insert reviewed rows into charts(url,brand,csv,units,kind,source), using cm/in and body/garment. Only exact URL matches are reused. The search links open a browser search, not automated retrieval. Screenshot upload is a preview with manual transcription. Live retailer extraction and browser interaction remain unverified. Do not deploy the URL fetcher publicly without network isolation and SSRF hardening.
