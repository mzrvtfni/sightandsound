import json
import re

y = open("2022aa.json", "r")
z = open("2022ab.json", "w")
orig = json.loads(y.read())
with open("2022_b.json", "r") as f:
  ballots = json.loads(f.read())
  for x in ballots:
    try:
      x["director"] = next(i for i in orig if re.sub(" +", " ", i["name"]).strip() == x["name"])["director"]
    except:
      print("a", x)
      quit()
  z.write(json.dumps(ballots))
y.close()
z.close()
  