import requests
import lxml.html
import re
import html
import unicodedata
import json
from dataclasses import dataclass

@dataclass
class Movie:
  title: str
  year: int

i = 0

file_2012 = open('2012_b.json', 'r')
file_2022 = open('2022ac.json', 'a')

def get_ballot_2012(voter):
  ballot_page = requests.get(voter.url).text
  ballot_root = lxml.html.fromstring(ballot_page)
  return {
    "movies": [
    Movie(
      title = restore_articles(el[0].xpath('string()')),
      year = int(el[1].xpath('string()') or 0),
    )
    for el in ballot_root.findall(".//tr")
   ],
    "comments": ballot_root.cssselect("[class^=\"VoterPage__Comment\"]").text_content(),
  }

def get_ballot_2022(voter):
  ballot_page = requests.get(f"https://bfi.org.uk{voter.url}").text
  ballot_root = lxml.html.fromstring(ballot_page)

  comment =  ballot_root.cssselect("[class^=\"VoterPage__Comment\"]")
  return { "movies": [
    Movie(
      title = el[0].text_content(),
      year = int((re.search(r'\d+', el[1].text).group()
 if re.search(r'\d+', el[1].text) else (re.search(r'\d+', el[2].text).group() if re.search(r'\d+', el[2].text) else 0)) if el[1].text else 0),
    )
    for el in ballot_root.findall(".//tbody/tr")
  ],
  "comments": comment[0].text_content() if len(comment) > 0 else "",
         }



class Voter:
  def __init__(self, name, director, url, year):
    global i
    i = i + 1
    print(i)
    if i > 2115:
      self.name = name
      self.director = director
      self.url = url
      ballot = get_ballot_2022(self)
      self.movies = [vars(movie) for movie in ballot["movies"]]
      self.comments = ballot["comments"]
      file_2022.write(json.dumps(vars(self)) + "\n")

def restore_articles(movie_title):
  # They move English, French, and some Italian articles to the end
  return re.sub(
    r"(.*), (the|a|an|un|une|le|la|les|l'|il)( \(.*|$)",
    r"\2 \1\3",
    movie_title,
    flags = re.IGNORECASE,
  )
"""
page_2012 = requests.get("https://www2.bfi.org.uk/films-tv-people/sightandsoundpoll2012/voters").text

root = lxml.html.fromstring(page_2012)
voters_2012 = [
  Voter(
    name = html.unescape(el[0].xpath("string()")),
    director = (el[1].xpath("string()").lower() == "director"),
    url = el[0].find(".//a").get("href"),
    year = "2012",
  ) for el in root.findall(".//tr")
]
"""

page_2022 = requests.get("https://www.bfi.org.uk/sight-and-sound/greatest-films-all-time/all-voters").text

root = lxml.html.fromstring(page_2022)

voters_2022 = [
  Voter(
    name = html.unescape(el[0].xpath("string()")),
    director = (el[1].xpath("string()") == "director"),
    url = el[0].find(".//a").get("href"),
    year = "2022",
  ) for el in root.findall(".//dl/dl")
]

file_2022.close()