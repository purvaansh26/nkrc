import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer, util

MODEL_NAME= "paraphrase-multilingual-MiniLM-L12-v2"

df= pd.read_csv("data/manifesto_chunks.csv")
df=df.drop_duplicates(subset="text",keep="first")

model= SentenceTransformer(MODEL_NAME)

vectors=model.encode(
    df["text"].tolist(),
    batch_size=32,
    show_progress_bar=True,
    normalize_embeddings=True)
print("shape: ", vectors.shape)

np.save("data/chunk_emebeddings.npy",vectors )

question="what is promised for farmers?"
ques_vec=model.encode(question, normalize_embeddings=True)
scores=util.cos_sim(ques_vec, vectors)[0]
top=scores.argsort(descending=True)[:3]

for i in top:
    i = int(i)                                   # tensor → plain Python number
    row = df.iloc[i]
    print(round(float(scores[i]), 3), row["party"], "page", row["page"], "|", row["text"][:150])
