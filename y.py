import json
import re

x = open("2012_b.json", "r") 
y = open("2022ab.json", "r")
old = json.loads(x.read())
new = json.loads(y.read())
old_guys = [x for x in new if any(d["name"] == x["name"] for d in old)]
new_guys = [x for x in new if not any(d["name"] == x["name"] for d in old)]

top20 = [
  ["Citizen Kane", 1941],
  ["Vertigo", 1958],
  ["2001: A Space Odyssey", 1968],
  ["La Règle du jeu", 1939],
  ["Tokyo Story", 1953],
  ["8½", 1963],
  ["The Godfather", 1972],
  ["Sunrise", 1927],
  ["Sunrise: A Song of Two Humans", 1927],
  ["The Searchers", 1956],
  ["Seven Samurai", 1954],
  ["Apocalypse Now", 1979],
  ["Singin' in the Rain", 1952],
  ["Bicycle Thieves", 1948],
  ["Battleship Potemkin", 1925],
  ["Taxi Driver", 1976],
  ["Breathless", 1960],
  ["À bout de souffle", 1960],
  ["L'Atalante", 1934],
  ["The Passion of Joan of Arc", 1928],
  ["Persona", 1966],
  ["Man with a Movie Camera", 1929],
]

decades = [
  [1800, 1899],
  [1900, 1909],
  [1910, 1919],
  [1920, 1929],
  [1930, 1939],
  [1940, 1949],
  [1950, 1959],
  [1960, 1969],
  [1970, 1979],
  [1980, 1989],
  [1990, 1999],
  [2000, 2009],
  [2010, 2019],
  [2020, 2029],
]


def get_top(ls, type=None):
  print([old, new, old_guys, new_guys].index(ls), type)
  print(len([d for d in ls if not (type and (type == "director") != d["director"])]))
  movies = {}
  decs = {}
  total = 0
  intop = 0
  for d in ls:
    if type and (type == "director") != d["director"]:
      continue

    total += 1

    checkedtop = False

    for mov in d["movies"]:
      if not mov["title"]:
        continue
      if not checkedtop and any(x[0] == mov["title"] and x[1] == int(mov["year"]) for x in top20):
        intop += 1
        
      key = f"{mov['title']} ({mov['year']})"
      if key not in movies:
        movies[key] = 1
      else:
        movies[key] += 1
      for x in decades:
        if re.search(r'\d+', str(mov["year"])):
          mov["year"] = int(re.search(r'\d+', str(mov["year"])).group())
        else:
          mov["year"] = 0
        if mov["year"] >= x[0] and mov["year"] <= x[1]:
          if x[0] in decs:
            decs[x[0]] += 1
          else:
            decs[x[0]] = 1
  print('\n'.join([f"{i+1}: {x[0]}, {x[1]}" for i, x in enumerate(sorted(movies.items(), reverse=True, key=lambda item: item[1])[:100])]))
  print('\n'.join([str(x) for x in sorted(decs.items(), reverse=True, key=lambda item: item[1])]))
  print(100 * intop / total)
get_top(old)
get_top(new)
get_top(old_guys)
get_top(new_guys)
get_top(old, "critic")
get_top(new, "critic")
get_top(old_guys, "critic")
get_top(new_guys, "critic")
get_top(old, "director")
get_top(new, "director")
get_top(old_guys, "director")
get_top(new_guys, "director")

x.close()
y.close()