"""Look up an exact device name and its repair guides in the public iFixit API."""

import argparse
import json
import re
from urllib.error import URLError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import urlopen


def fetch(path):
    with urlopen("https://www.ifixit.com/api/2.0/" + path, timeout=20) as response:
        return json.load(response)


def key(text):
    return re.sub(r"[\s_-]", "", text.casefold())


def lookup(model):
    results = fetch("search/" + quote(model, safe=""))["results"]
    for item in results:
        url = item.get("url", "")
        if not url.startswith("https://www.ifixit.com/Device/"):
            continue
        slug = unquote(urlsplit(url).path.split("/")[-1])
        if key(model) not in (key(item["title"]), key(slug)):
            continue
        device = fetch("wikis/CATEGORY/" + quote(slug, safe=""))
        if key(device["title"]) != key(item["title"]):
            continue
        print(device["title"], url)
        for guide in device["guides"]:
            print(guide["title"], guide["url"])
        return
    print("No exact device match. Check the manufacturer and other teardown sources.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", help="Public brand and model, e.g. Sony WH-1000XM4")
    args = parser.parse_args()
    try:
        lookup(args.model.strip())
    except (URLError, TimeoutError, ValueError, KeyError) as error:
        parser.exit(1, f"iFixit lookup unavailable: {error}\n")
