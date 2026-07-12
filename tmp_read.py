import os

if os.path.exists("tmp_result.json"):
    print(open("tmp_result.json", encoding="utf-8").read())
else:
    print("NOT_YET")
