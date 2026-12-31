import pandas as pd

CHUNK_WORDS=200
OVERLAP=30
STEP=CHUNK_WORDS - OVERLAP

pages=pd.read_csv("data/manifesto_pages.csv")
pages["text"]=pages["text"].fillna("")

chunks=[]

for row in pages.itertuples():
    text=" ".join(row.text.split())
    if len(text)<50:
        continue

    words=text.split()
    for chunk_no, start in enumerate(range(0,len(words), STEP),start=1):
        window=words[start:start+CHUNK_WORDS]
        chunks.append({
            "party": row.party,"year": row.year,"page": row.page,"chunk_no": chunk_no,"text": " ".join(window),"source_url": row.source_url,
        })

df=pd.DataFrame(chunks)
df = df.drop_duplicates(subset="text", keep="first").reset_index(drop=True)
df.to_csv("data/manifesto_chunks.csv", index=False, encoding="utf-8")


# step 6: quality check
print(df.groupby("party").size())                 # number of chunks per party
print(df.iloc[0]["text"][:300]) 
print("saved", len(df), "chunks")
print(df[df.party == "INC"].iloc[5]["text"][:300])