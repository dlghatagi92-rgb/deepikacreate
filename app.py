import cv2
import mediapipe as mp
import pyautogui
import time
import math
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
import screen_brightness_control as sbc

# ✅ Camera setup
cap = cv2.VideoCapture(0)

# ✅ Mediapipe setup
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(max_num_hands=1)
mp_draw = mp.solutions.drawing_utils

# ✅ Screen size
screen_w, screen_h = pyautogui.size()

# ✅ Volume setup
devices = AudioUtilities.GetSpeakers()
interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
volume = cast(interface, POINTER(IAudioEndpointVolume))

def change_volume(amount):
    current = volume.GetMasterVolumeLevelScalar()
    new_volume = max(0.0, min(1.0, current + amount))
    volume.SetMasterVolumeLevelScalar(new_volume, None)
    print(f"🔊 Volume: {int(new_volume*100)}%")

# ✅ Brightness setup
def change_brightness(amount):
    current = sbc.get_brightness(display=0)[0]
    new_brightness = max(0, min(100, current + amount))
    sbc.set_brightness(new_brightness)
    print(f"☀ Brightness: {new_brightness}%")

# ✅ Helper functions
def fingers_up(hand_landmarks):
    """Return which fingers are up: [Thumb, Index, Middle, Ring, Pinky]"""
    fingers = []
    tip_ids = [4, 8, 12, 16, 20]

    # Thumb
    if hand_landmarks.landmark[tip_ids[0]].x < hand_landmarks.landmark[tip_ids[0] - 1].x:
        fingers.append(1)
    else:
        fingers.append(0)

    # Other fingers
    for id in range(1, 5):
        if hand_landmarks.landmark[tip_ids[id]].y < hand_landmarks.landmark[tip_ids[id] - 2].y:
            fingers.append(1)
        else:
            fingers.append(0)
    return fingers

def distance(lm1, lm2):
    """Euclidean distance between two landmarks"""
    return math.hypot(lm1.x - lm2.x, lm1.y - lm2.y)

def print_once(action):
    """Print only if the action changed"""
    global last_printed
    if action != last_printed:
        print(f"👉 {action}")
        last_printed = action

# ✅ State variables
CLICK_DELAY = 0.7
last_action_time = 0
dragging = False
last_printed = ""
last_hand_size = None
last_pinch_x, last_pinch_y = None, None
open_palm_start = None

print("✅ Hand Gesture Control Started! (Press ESC to quit)")

while True:
    success, img = cap.read()
    img = cv2.flip(img, 1)
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    results = hands.process(img_rgb)

    if results.multi_hand_landmarks:
        handLms = results.multi_hand_landmarks[0]
        mp_draw.draw_landmarks(img, handLms, mp_hands.HAND_CONNECTIONS)

        fingers = fingers_up(handLms)
        current_time = time.time()

        # Landmarks
        thumb_tip = handLms.landmark[4]
        index_tip = handLms.landmark[8]
        middle_tip = handLms.landmark[12]

        # Screen coords
        h, w, _ = img.shape
        cx, cy = int(index_tip.x * w), int(index_tip.y * h)

        # ✅ Cursor movement (Index + Middle up)
        if fingers == [0, 1, 1, 0, 0]:
            screen_x = int(index_tip.x * screen_w)
            screen_y = int(index_tip.y * screen_h)
            pyautogui.moveTo(screen_x, screen_y)
            print_once("🖱 Moving Cursor")

            # ✅ Double Click (index + middle pinch)
            if distance(index_tip, middle_tip) < 0.03 and (current_time - last_action_time) > CLICK_DELAY:
                pyautogui.doubleClick()
                print_once("✅ Double Click")
                last_action_time = current_time

        # ✅ Left Click
        elif fingers == [0, 1, 0, 0, 0] and (current_time - last_action_time) > CLICK_DELAY:
            pyautogui.click()
            print_once("🖱 Left Click")
            last_action_time = current_time

        # ✅ Right Click
        elif fingers == [0, 0, 1, 0, 0] and (current_time - last_action_time) > CLICK_DELAY:
            pyautogui.rightClick()
            print_once("🖱 Right Click")
            last_action_time = current_time

        # ✅ Drag mode (Fist)
        elif fingers == [0, 0, 0, 0, 0]:
            if not dragging:
                pyautogui.mouseDown()
                dragging = True
                print_once("✊ Dragging Started")
        else:
            if dragging:
                pyautogui.mouseUp()
                dragging = False
                print_once("✋ Dragging Released")

        # ✅ Scroll (Thumb up / Pinky up)
        if fingers == [1, 0, 0, 0, 0]:
            pyautogui.scroll(50)
            print_once("⬆ Scroll Up")
        elif fingers == [0, 0, 0, 0, 1]:
            pyautogui.scroll(-50)
            print_once("⬇ Scroll Down")

        # ✅ Zoom (Rock gesture: Index + Pinky up)
        x_list = [lm.x for lm in handLms.landmark]
        y_list = [lm.y for lm in handLms.landmark]
        min_y, max_y = min(y_list), max(y_list)
        hand_size = (max_y - min_y)

        if fingers == [0, 1, 0, 0, 1]:
            print_once("🔍 Zoom Mode")
            if last_hand_size is not None:
                diff = hand_size - last_hand_size
                if diff > 0.02:
                    pyautogui.keyDown('ctrl')
                    pyautogui.scroll(50)
                    pyautogui.keyUp('ctrl')
                    print_once("🔍 Zoom In")
                elif diff < -0.02:
                    pyautogui.keyDown('ctrl')
                    pyautogui.scroll(-50)
                    pyautogui.keyUp('ctrl')
                    print_once("🔍 Zoom Out")
            last_hand_size = hand_size
        else:
            last_hand_size = None

        # ✅ Volume & Brightness (Thumb + Index pinch)
        pinch_distance = distance(thumb_tip, index_tip)

        if pinch_distance < 0.04:
            pinch_x, pinch_y = index_tip.x, index_tip.y
            if last_pinch_x is not None and last_pinch_y is not None:
                dx = pinch_x - last_pinch_x
                dy = pinch_y - last_pinch_y

                # Volume
                if abs(dy) > 0.01:
                    if dy < 0:
                        change_volume(0.02)
                        print_once("🔊 Volume Up")
                    else:
                        change_volume(-0.02)
                        print_once("🔉 Volume Down")

                # Brightness
                if abs(dx) > 0.01:
                    if dx > 0:
                        change_brightness(5)
                        print_once("☀ Brightness Up")
                    else:
                        change_brightness(-5)
                        print_once("☀ Brightness Down")

            last_pinch_x, last_pinch_y = pinch_x, pinch_y
        else:
            last_pinch_x, last_pinch_y = None, None

        # ✅ Exit Gesture (Open palm for 3 sec)
        if fingers == [1, 1, 1, 1, 1]:
            if open_palm_start is None:
                open_palm_start = time.time()
            elif time.time() - open_palm_start > 3:
                print("🛑 Exit Gesture Detected — Closing App")
                break
        else:
            open_palm_start = None

    cv2.imshow("Hand Gesture Controller", img)
    if cv2.waitKey(5) & 0xFF == 27:  # ESC key
        break

cap.release()
cv2.destroyAllWindows()
