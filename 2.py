import csv
import json
import itertools

def chunks(lst, n):
  for i in range(0, len(lst), n):
    yield lst[i:i + n]


ballots = open("ballots.csv", newline="")
reader = csv.reader(ballots)
voters = []
for row in reader:
  voters.append({
    "name": row[0],
    "movies": [{"title": m[0], "year": m[1]} for m in chunks(row[3:], 3)]
  })

file_2012 = open('2022_b.json', 'w')
file_2012.write(json.dumps(voters))
file_2012.close()

ballots.close()