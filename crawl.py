import re, urllib.request, os, json

BASE = "https://linux1st.com/"
os.makedirs("pages", exist_ok=True)

# Get list of pages from archives.html
html = urllib.request.urlopen(BASE + "archives.html").read().decode("utf-8", "replace")
urls = sorted(set(re.findall(r'href="\./([0-9][^"]+\.html)"', html)))
print(f"found {len(urls)} pages")

for u in urls:
    dest = os.path.join("pages", u)
    if not os.path.exists(dest):
        data = urllib.request.urlopen(BASE + u).read()
        open(dest, "wb").write(data)
        print("saved", u)

print("done")