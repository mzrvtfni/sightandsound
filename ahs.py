import json

file = open('2022ac.json', 'r')

x = file.read().split('\n')
i = 0
for voter in x:
  j = json.loads(voter)
  if not any(movie["title"]=="Citizen Kane" for movie in j["movies"]):
    if "Citizen" in j["comments"] or "Kane" in j["comments"]:
      print(j["movies"])
      print(j["name"], j["comments"])
      i = i + 1
      print(i)