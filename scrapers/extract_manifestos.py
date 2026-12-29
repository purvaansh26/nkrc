from pypdf import PdfReader  # reads pdf files
import pandas as pd          # saves the table as csv

YEAR = 2024
PDFS = { "BJP": ("raw/manifestos/bjp_2024.pdf", "https://www.bjp.org/bjp-manifesto-2024"),
        "INC": ("raw/manifestos/congress_2024.pdf", "https://inc.in/media/manifesto"),
        "AAP": ("raw/manifestos/aap_2024.pdf","https://archive.aamaadmiparty.org/ten-guarantees-of-kejriwal-to-the-country")}

rows = []  #one dict per page will go in here

for party, (path, url) in PDFS.items():# each pair is (key,value), and here the value is itself a pair (path, url)
    reader=PdfReader(path)
    for num, page in enumerate(reader.pages, start=1): # This loop reads each page and store info as a dict in the rows [].example {"party": "BJP", "year": 2024, "page": 1, "text": "Our vision…", "source_url": "…"}
        text = page.extract_text() or "" # text stores the page's text and if page contains only picture and not text it is stored as an empty string
        rows.append(
            {"party": party,"year": YEAR,"page": num,"text": text,"source_url": url}
        )
    party_rows=[r for r in rows if r["party"]==party]
    empty=sum(1 for r in party_rows if r["text"].strip()=="")# counts image only pages
    print(party, "pages:", len(party_rows), "| empty:", empty)

pd.DataFrame(rows).to_csv("data/manifesto_pages.csv", index=False, encoding="utf-8")#saves the text in UTF-8, which can store any language's characters,manifestos can contain ₹, Hindi or Punjabi text, and without UTF-8 those characters can turn into garbage on Windows  
print("saved data/manifesto_pages.csv")

