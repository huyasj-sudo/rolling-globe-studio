#!/usr/bin/env python3
"""제미나이에게 질문을 보내고 답을 출력한다 (교차 분석용 두 번째 의견).

사용법:
  python3 gemini.py "질문"                       # 질문만
  python3 gemini.py "질문" 자료1.md 자료2.json    # 파일 내용을 함께 보냄
  echo "질문" | python3 gemini.py -               # 표준입력
  GEMINI_MODEL=gemini-pro-latest python3 gemini.py "질문"   # 모델 바꾸기

API 키는 코드에 없다. 클라우드 환경의 Network secrets
(generativelanguage.googleapis.com, 헤더 x-goog-api-key)에 저장된 키를
프록시가 요청에 넣어 준다. 로컬에서 쓸 때는 GEMINI_API_KEY 환경변수.
무료 등급: Flash 계열만 됨. Pro는 429(한도 초과).
"""
import json
import os
import sys
import urllib.error
import urllib.request

MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"


def ask(prompt: str) -> str:
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
    req = urllib.request.Request(URL, data=body, headers={
        "Content-Type": "application/json",
        # 클라우드에서는 프록시가 실제 키로 바꿔 넣는다.
        "x-goog-api-key": os.environ.get("GEMINI_API_KEY", "replaced-by-proxy"),
    })
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        err = json.loads(e.read() or b"{}").get("error", {})
        sys.exit(f"제미나이 오류 {e.code}: {err.get('message', '')[:300]}")
    parts = d["candidates"][0]["content"].get("parts", [])
    return "".join(p.get("text", "") for p in parts)


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    prompt = sys.stdin.read() if sys.argv[1] == "-" else sys.argv[1]
    for path in sys.argv[2:]:
        with open(path, encoding="utf-8") as f:
            prompt += f"\n\n--- {path} ---\n{f.read()}"
    print(ask(prompt))


if __name__ == "__main__":
    main()
