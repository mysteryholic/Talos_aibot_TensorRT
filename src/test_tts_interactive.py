import os
import sys

def main():
    print("="*50)
    print("  TTS 스피커 고속 테스트 도구")
    print("="*50)
    print("엔진을 로딩하는 중입니다. (약 5~10초 대기)...")
    
    from src.tts.engine import get_tts_engine
    
    try:
        engine = get_tts_engine()
        print("✅ TTS 엔진 로딩 완료!")
    except Exception as e:
        print(f"❌ TTS 엔진 로딩 실패: {e}")
        sys.exit(1)
        
    print("\n테스트할 문장을 입력하세요. (종료하려면 'exit' 또는 'quit' 입력)")
    
    while True:
        try:
            text = input("\n📝 입력: ")
            text = text.strip()
            
            if not text:
                continue
            if text.lower() in ['exit', 'quit', 'q']:
                print("종료합니다.")
                break
                
            print(f"🔊 스피커로 출력 시도 중: '{text}'")
            engine.speak(text)
            print("✅ 출력 완료 (aplay 프로세스 종료됨)")
            
        except KeyboardInterrupt:
            print("\n종료합니다.")
            break
        except Exception as e:
            print(f"❌ 재생 중 오류 발생: {e}")

if __name__ == "__main__":
    main()
