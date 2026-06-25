import cv2
import mediapipe as mp
import pyautogui
import time

# Disable pyautogui delay to make keypresses responsive
pyautogui.PAUSE = 0.0

# Initialize MediaPipe Hands namespace safely
mp_hands = mp.solutions.hands

# Cooldown configuration (in seconds)
COOLDOWN_DELAY = 0.4  # Adjust this to control sensitivity/spam rate

def count_fingers(hand_landmarks, hand_label):
    """
    Returns a list of 5 elements representing finger status (1 for open, 0 for closed).
    Order: Thumb, Index, Middle, Ring, Pinky
    """
    fingers = []
    
    # Landmarks map:
    # 4: THUMB_TIP, 3: THUMB_IP
    # 8: INDEX_TIP, 6: INDEX_PIP
    # 12: MIDDLE_TIP, 10: MIDDLE_PIP
    # 16: RING_TIP, 14: RING_PIP
    # 20: PINKY_TIP, 18: PINKY_PIP
    
    # Thumb: depend on handedness (anatomical left vs right)
    # With palm facing camera:
    # Right hand: thumb tip x is less than IP joint x.
    # Left hand: thumb tip x is greater than IP joint x.
    if hand_label == "Right":
        if hand_landmarks.landmark[4].x < hand_landmarks.landmark[3].x:
            fingers.append(1)
        else:
            fingers.append(0)
    else: # "Left"
        if hand_landmarks.landmark[4].x > hand_landmarks.landmark[3].x:
            fingers.append(1)
        else:
            fingers.append(0)
            
    # Index finger
    if hand_landmarks.landmark[8].y < hand_landmarks.landmark[6].y:
        fingers.append(1)
    else:
        fingers.append(0)
        
    # Middle finger
    if hand_landmarks.landmark[12].y < hand_landmarks.landmark[10].y:
        fingers.append(1)
    else:
        fingers.append(0)
        
    # Ring finger
    if hand_landmarks.landmark[16].y < hand_landmarks.landmark[14].y:
        fingers.append(1)
    else:
        fingers.append(0)
        
    # Pinky finger
    if hand_landmarks.landmark[20].y < hand_landmarks.landmark[18].y:
        fingers.append(1)
    else:
        fingers.append(0)
        
    return fingers

def main():
    # Initialize MediaPipe Hands tracker
    hands = mp_hands.Hands(
        static_image_mode=False,
        max_num_hands=2,
        min_detection_confidence=0.7,
        min_tracking_confidence=0.7
    )
    mp_drawing = mp.solutions.drawing_utils
    
    # Custom styling for landmarks drawing
    landmark_style = mp_drawing.DrawingSpec(color=(0, 165, 255), thickness=2, circle_radius=3)    # Orange joints
    connection_style = mp_drawing.DrawingSpec(color=(255, 255, 0), thickness=2)                 # Cyan lines

    # Open Webcam
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[Error] Could not open webcam.")
        return

    # Print clean console UI
    print("==============================================================")
    print("      SUBWAY SURFERS HAND GESTURE CONTROLLER ACTIVE           ")
    print("==============================================================")
    print("Controls:")
    print("  - Thumbs Up Only     -> START GAME (1st time) / HOVERBOARD (2nd time)")
    print("  - 1 Finger raised    -> JUMP (Up Arrow)")
    print("  - 0 Fingers (Fist)   -> ROLL (Down Arrow)")
    print("  - Left Palm open     -> LEFT (Left Arrow)")
    print("  - Right Palm open    -> RIGHT (Right Arrow)")
    print("")
    print("Safety & Controls:")
    print("  - Move mouse to any screen corner to trigger PyAutoGUI fail-safe.")
    print("  - Press 'q' in the camera window to exit.")
    print("==============================================================")

    last_press_time = 0
    fps_time = time.time()
    fps_counter = 0
    fps = 0

    # State variables for thumbs up sequences & autostart click
    thumbs_up_active_in_prev_frame = False
    last_thumbs_up_time = 0.0
    thumbs_up_sequence_count = 0
    game_start_clicked = False

    while cap.isOpened():
        success, frame = cap.read()
        if not success:
            print("[Warning] Empty camera frame received.")
            continue

        # Get frame dimensions
        height, width, _ = frame.shape

        # Mirror the frame horizontally for an intuitive display
        frame = cv2.flip(frame, 1)

        # Convert to RGB for MediaPipe
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Process landmarks
        results = hands.process(rgb_frame)

        # Action evaluation variables
        left_hand_present = False
        right_hand_present = False
        left_fingers_open = []
        right_fingers_open = []

        if results.multi_hand_landmarks:
            for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                # Draw customized landmarks on frame
                mp_drawing.draw_landmarks(
                    frame,
                    hand_landmarks,
                    mp_hands.HAND_CONNECTIONS,
                    landmark_style,
                    connection_style
                )

                # Get handedness label
                hand_label = results.multi_handedness[idx].classification[0].label # "Left" or "Right"
                
                # Extract fingers status as 'fingers_open'
                fingers_open = count_fingers(hand_landmarks, hand_label)
                total_fingers = sum(fingers_open)

                if hand_label == "Left":
                    left_hand_present = True
                    left_fingers_open = fingers_open
                elif hand_label == "Right":
                    right_hand_present = True
                    right_fingers_open = fingers_open

                # Draw hand info near the wrist
                wrist_landmark = hand_landmarks.landmark[0]
                wrist_x = int(wrist_landmark.x * width)
                wrist_y = int(wrist_landmark.y * height)
                cv2.putText(
                    frame,
                    f"{hand_label} ({total_fingers} Fg)",
                    (wrist_x - 30, wrist_y + 35),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2,
                    cv2.LINE_AA
                )

        # Determine if Thumbs Up is active on any hand
        is_thumbs_up = False
        if left_hand_present and left_fingers_open == [1, 0, 0, 0, 0]:
            is_thumbs_up = True
        elif right_hand_present and right_fingers_open == [1, 0, 0, 0, 0]:
            is_thumbs_up = True

        left_count = sum(left_fingers_open) if left_hand_present else 0
        right_count = sum(right_fingers_open) if right_hand_present else 0

        # Determine the action and the key to press
        action = "NEUTRAL"
        key_to_press = None

        if is_thumbs_up:
            current_time = time.time()
            if not thumbs_up_active_in_prev_frame:
                # Rising edge of Thumbs Up gesture
                # Sequence 1: START GAME (press 'space' once)
                # Sequence 2: HOVERBOARD (press 'space' twice within 3 seconds)
                if current_time - last_thumbs_up_time > 3.0:
                    thumbs_up_sequence_count = 1
                    action = "HOVERBOARD"
                    key_to_press = "space"
                else:
                    thumbs_up_sequence_count = 2
                    action = "HOVERBOARD"
                    key_to_press = "double_space"
                last_thumbs_up_time = current_time
            else:
                action = "HOVERBOARD"
        else:
            # We are not in a Thumbs Up gesture
            # 0. Both Hands Fully Open -> NEUTRAL (rest state)
            both_hands_open = (left_hand_present and left_count == 5) and (right_hand_present and right_count == 5)
            if both_hands_open:
                pass  # action stays "NEUTRAL"
            # 1. Left Hand Fully Open (only left)
            elif left_hand_present and left_count == 5:
                action = "LEFT"
                key_to_press = "left"
            # 2. Right Hand Fully Open (only right)
            elif right_hand_present and right_count == 5:
                action = "RIGHT"
                key_to_press = "right"
            # 3. 1 Finger Raised (Total count == 1, but not just the thumb)
            elif (left_hand_present and left_count == 1 and left_fingers_open != [1, 0, 0, 0, 0]) or \
                 (right_hand_present and right_count == 1 and right_fingers_open != [1, 0, 0, 0, 0]):
                action = "JUMP"
                key_to_press = "up"
            # 4. 0 Fingers Raised (Total count == 0 / closed fist)
            elif (left_hand_present and left_count == 0) or (right_hand_present and right_count == 0):
                action = "ROLL"
                key_to_press = "down"

        # Update state tracking for prev frame
        thumbs_up_active_in_prev_frame = is_thumbs_up

        # Check if first valid action is detected to autostart / focus game
        if action != "NEUTRAL" and not game_start_clicked:
            screen_width, screen_height = pyautogui.size()
            click_x = screen_width // 2
            click_y = screen_height // 2
            print(f"[Autostart] First action '{action}' detected! Clicking screen center ({click_x}, {click_y}) to focus game window...")
            pyautogui.click(click_x, click_y)
            game_start_clicked = True
            time.sleep(0.5) # Small sleep to ensure click focus is registered

        # Check cooldown and trigger keypress
        current_time = time.time()
        cooldown_remaining = max(0.0, COOLDOWN_DELAY - (current_time - last_press_time))
        is_ready = cooldown_remaining == 0.0

        if key_to_press is not None and is_ready:
            if key_to_press == "double_space":
                pyautogui.press("space")
                time.sleep(0.08)
                pyautogui.press("space")
                print(f"[Key Simulated] Double-pressing 'space' for action '{action}'")
            else:
                pyautogui.press(key_to_press)
                print(f"[Key Simulated] Pressing '{key_to_press}' for action '{action}'")
            last_press_time = current_time

        # --- DRAW HUD OVERLAY ---
        # 1. Semi-transparent black banner at the top
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (width, 80), (20, 20, 20), -1)
        frame = cv2.addWeighted(overlay, 0.6, frame, 0.4, 0)

        # 2. Draw Subway Surfers Header on the top-left
        cv2.putText(
            frame,
            "SUBWAY SURFERS CONTROLLER",
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2,
            cv2.LINE_AA
        )

        # 3. Draw Hand States HUD details on the top-left
        left_hand_desc = "Fist (Roll)" if (left_hand_present and sum(left_fingers_open) == 0) else (f"{sum(left_fingers_open)} Fg" if left_hand_present else "None")
        right_hand_desc = "Fist (Roll)" if (right_hand_present and sum(right_fingers_open) == 0) else (f"{sum(right_fingers_open)} Fg" if right_hand_present else "None")
        cv2.putText(
            frame,
            f"L Hand: {left_hand_desc}  |  R Hand: {right_hand_desc}",
            (20, 65),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (200, 200, 200),
            1,
            cv2.LINE_AA
        )

        # 4. Draw current action string clearly in bright green on the top right quadrant
        cv2.putText(
            frame,
            f"ACTION: {action}",
            (int(width * 0.52), 48),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.9,
            (0, 255, 0), # Bright green
            3,
            cv2.LINE_AA
        )

        # 5. Draw cooldown indicator bar
        bar_x = width - 210
        bar_y = 52
        bar_width = 190
        bar_height = 12
        
        cv2.rectangle(frame, (bar_x, bar_y), (bar_x + bar_width, bar_y + bar_height), (50, 50, 50), -1)
        
        if is_ready:
            # Full green bar
            cv2.rectangle(frame, (bar_x, bar_y), (bar_x + bar_width, bar_y + bar_height), (0, 255, 0), -1)
            cv2.putText(frame, "READY", (bar_x + 65, bar_y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1, cv2.LINE_AA)
        else:
            # Shrinking orange bar
            ratio = (COOLDOWN_DELAY - cooldown_remaining) / COOLDOWN_DELAY
            fill_width = int(bar_width * ratio)
            cv2.rectangle(frame, (bar_x, bar_y), (bar_x + fill_width, bar_y + bar_height), (0, 165, 255), -1)
            cv2.putText(frame, "COOLDOWN", (bar_x + 55, bar_y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 165, 255), 1, cv2.LINE_AA)

        # Calculate and draw FPS
        fps_counter += 1
        if current_time - fps_time >= 1.0:
            fps = fps_counter
            fps_counter = 0
            fps_time = current_time
            
        cv2.putText(
            frame,
            f"FPS: {fps} | Autostart: {'ACTIVE' if game_start_clicked else 'WAITING'}",
            (20, height - 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
            cv2.LINE_AA
        )

        # Display Frame
        cv2.imshow("Subway Surfers Gesture Controller", frame)

        # Break loop with 'q'
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    hands.close()

if __name__ == "__main__":
    main()
