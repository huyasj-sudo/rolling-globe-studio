# rolling-globe-studio

유튜브 채널 **굴러라지구본 (@rolling_globe)** 쇼츠 제작 도구.
실제 지리 데이터(Natural Earth)로 지도 애니메이션을 렌더링하고, 한국어 AI 내레이션·자막·배경음까지 합쳐 1080×1920 mp4를 만든다.

## 빠른 시작
```bash
./setup.sh          # 폰트, 지도 데이터, 파이썬 패키지
./build.sh imjin    # -> out/imjin_supply_shorts.mp4
./build.sh korea    # -> out/korea_upsidedown_shorts.mp4
```

## 구성
| 경로 | 내용 |
| --- | --- |
| `render.py` | 공통 엔진 + "지도를 거꾸로 뒤집자" 편. 카메라(회전·확대), 배지, 라벨, 화살표, 가라오케 자막, 나침반 |
| `tts.py`, `audio.py` | 위 편의 내레이션(Edge TTS) / 배경음·효과음 합성 및 믹싱 |
| `imjin/` | "임진왜란, 일본이 못 이긴 진짜 이유" 편. `render.py`를 라이브러리로 가져다 씀. **새 편의 템플릿** |
| `setup.sh` / `build.sh` | 준비 / 한 번에 빌드 |

## 새 편 만들기
`imjin/` 폴더를 복사해서 `tts.py`의 대본, `imjin.py`의 지명·경로·장면·카메라 키프레임, `audio.py`의 효과음 타이밍을 바꾼다. 자세한 절차는 `.claude/skills/new-short/SKILL.md`.

## 필요한 네트워크
- `speech.platform.bing.com` (Edge 한국어 음성)
- GitHub raw (폰트, Natural Earth)

## 라이선스 메모
- 폰트: Black Han Sans, Noto Sans KR (SIL OFL)
- 지도: Natural Earth (퍼블릭 도메인)
- 배경음·효과음: 코드로 직접 합성 (저작권 문제 없음)
- 음성: Microsoft Edge 무료 음성. 수익화 채널의 상업적 이용 가능 여부는 약관 확인 필요
