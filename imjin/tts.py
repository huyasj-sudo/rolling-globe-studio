import asyncio, json, os, sys, edge_tts
D=sys.argv[1]
LINES=[
 "1592년, 일본군은 부산에 상륙한 지 단 20일 만에 한양을 점령했습니다.",
 "그런데 왜, 끝내 조선을 무너뜨리지 못했을까요?",
 "답은 칼이 아니라, 지도 위의 보급선에 있습니다.",
 "일본의 계획은 수륙병진. 육군은 북으로 달리고,",
 "수군은 서해를 돌아, 식량과 병력을 실어 나르는 것이었죠.",
 "하지만 그해 여름, 이순신이 한산도 앞바다에서 학익진을 펼칩니다.",
 "일본 전선 59척이 격침되거나 나포됐고, 남해 바닷길이 막혔습니다.",
 "바다로 보급을 받지 못한 일본군은, 평양에서 더 나아가지 못했습니다.",
 "길게 늘어진 육로 보급선은 곳곳에서 의병의 습격을 받았고,",
 "조선의 곡창, 전라도는 끝까지 지켜졌습니다.",
 "전쟁의 승패는 칼이 아니라,",
 "쌀이 지나는 길에서 갈립니다.",
]
async def one(i,t):
    c=edge_tts.Communicate(t,"ko-KR-InJoonNeural",rate="+12%",pitch="-2Hz",boundary="WordBoundary",proxy=os.environ.get("HTTPS_PROXY"))
    words=[]
    with open(f"{D}/tts/{i:02d}.mp3","wb") as f:
        async for ch in c.stream():
            if ch["type"]=="audio": f.write(ch["data"])
            elif ch["type"]=="WordBoundary": words.append({"t":ch["offset"]/1e7,"d":ch["duration"]/1e7,"w":ch["text"]})
    return {"text":t,"words":words}
async def main():
    json.dump([await one(i,t) for i,t in enumerate(LINES)],open(f"{D}/tts/words.json","w"),ensure_ascii=False,indent=1)
os.makedirs(os.path.join(sys.argv[1],'tts'),exist_ok=True)
asyncio.run(main())
