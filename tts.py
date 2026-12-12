import asyncio, json, os, sys, edge_tts
W=sys.argv[1]
LINES=[
 "지도를 딱 180도만 뒤집어 보세요.",
 "한국이 완전히 다른 나라로 보입니다.",
 "우리가 매일 보는 지도에서 한반도는, 거대한 대륙 끝에 매달린 작은 반도죠.",
 "그런데 남쪽을 위로 두는 순간,",
 "한반도는 태평양을 향해 뻗어 나간 대륙의 최전선이 됩니다.",
 "바다 건너 일본에서 보면 정반대입니다.",
 "메이지 시대 일본은 한반도를, 일본의 심장을 겨눈 비수라고 불렀습니다.",
 "부산에서 규슈까지는 고작 이백 킬로미터.",
 "몽골의 일본 원정, 임진왜란, 청일전쟁과 러일전쟁, 그리고 한국전쟁까지.",
 "대륙과 바다의 강대국들은 늘 이 땅에서 부딪혔습니다.",
 "결국 한국은 변방의 반도가 아니라,",
 "대륙과 태평양을 잇는 전략의 심장부입니다.",
]
VOICE="ko-KR-InJoonNeural"
async def one(i,t):
    c=edge_tts.Communicate(t,VOICE,rate="+12%",pitch="-2Hz",boundary="WordBoundary",proxy=os.environ.get("HTTPS_PROXY"))
    words=[]
    with open(f"{W}/tts/{i:02d}.mp3","wb") as f:
        async for ch in c.stream():
            if ch["type"]=="audio": f.write(ch["data"])
            elif ch["type"]=="WordBoundary":
                words.append({"t":ch["offset"]/1e7,"d":ch["duration"]/1e7,"w":ch["text"]})
    return {"text":t,"words":words}
async def main():
    out=[await one(i,t) for i,t in enumerate(LINES)]
    json.dump(out,open(f"{W}/tts/words.json","w"),ensure_ascii=False,indent=1)
os.makedirs(os.path.join(sys.argv[1],'tts'),exist_ok=True)
asyncio.run(main())
