import cv2

# Jetson (원격 컴퓨터)의 비디오 스트림 주소 (경로에 /video_feed 가 붙어야 영상 데이터만 가져옴)
stream_url = "http://192.168.60.227:5005/video_feed"

# OpenCV의 VideoCapture로 네트워크 스트림 주소 연결
cap = cv2.VideoCapture(stream_url)

if not cap.isOpened():
    print("스트리밍 영상을 불러오지 못했습니다. 앱이 젯슨에서 실행 중인지 확인해주세요.")
    exit()

print("연결 성공! 화면을 종료하시려면 키보드 'q'를 누르세요.")

while True:
    ret, frame = cap.read()
    if not ret:
        print("네트워크 문제로 프레임이 끊겼습니다.")
        break
        
    # 로컬 컴퓨터에 실시간 영상을 창으로 띄우기
    cv2.imshow("Talos AIBot Remote Vision", frame)

    # 'q' 키를 누르면 루프 탈출
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
