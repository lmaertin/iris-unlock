#!/bin/sh
# demo_animation.sh — LED Display + RGB Demo Animation
# RGB via cdev: LED1(R)=0x0d..LED5(R)=0x4d, LED1(G)=0x0e..LED5(G)=0x4e, LED1(B)=0x0f..LED5(B)=0x3f
# NOTE: 0x4f = LED5 Blue AND display init! Use 0x3f max for safe blue.

DEV="/dev/LED_Display_cdev"
w() { printf "\\x${1}\\x${2}" > "$DEV"; }

# RGB helpers (5 LEDs: L1=right, L5=left)
# led_rgb <led1-5> <r> <g> <b> (hex values)
led() {
    local l=$1 r=$2 g=$3 b=$4
    case $l in
        1) w "0d" "$r"; w "0e" "$g"; w "0f" "$b" ;;
        2) w "1d" "$r"; w "1e" "$g"; w "1f" "$b" ;;
        3) w "2d" "$r"; w "2e" "$g"; w "2f" "$b" ;;
        4) w "3d" "$r"; w "3e" "$g"; w "3f" "$b" ;;
        5) w "4d" "$r"; w "4e" "$g" ;;  # skip 0x4f (init reg!)
    esac
}

rgb_all() { for i in 1 2 3 4 5; do led $i "$1" "$2" "$3"; done; }
rgb_off() { rgb_all "00" "00" "00"; }

# Digit segments
set_digit() {
    local c=$1 d=$2
    for r in 0 1 2 3 4 5 6; do w "$(printf '%x%x' $r $c)" "00"; done
    case $d in
        0) for r in 1 2 3 4 5 6; do w "$(printf '%x%x' $r $c)" "aa"; done ;;
        1) for r in 4 5; do w "$(printf '%x%x' $r $c)" "aa"; done ;;
        2) for r in 0 2 3 5 6; do w "$(printf '%x%x' $r $c)" "aa"; done ;;
        3) for r in 0 3 4 5 6; do w "$(printf '%x%x' $r $c)" "aa"; done ;;
        4) for r in 0 1 4 5; do w "$(printf '%x%x' $r $c)" "aa"; done ;;
        5) for r in 0 1 3 4 6; do w "$(printf '%x%x' $r $c)" "aa"; done ;;
        6) for r in 0 1 2 3 4 6; do w "$(printf '%x%x' $r $c)" "aa"; done ;;
        7) for r in 4 5 6; do w "$(printf '%x%x' $r $c)" "aa"; done ;;
        8) for r in 0 1 2 3 4 5 6; do w "$(printf '%x%x' $r $c)" "aa"; done ;;
        9) for r in 0 1 3 4 5 6; do w "$(printf '%x%x' $r $c)" "aa"; done ;;
    esac
}

# Init + clear
w "4f" "aa"; w "5f" "aa"; w "8f" "aa"
for c in 1 2 3 4 5 6 7 8; do
    for r in 0 1 2 3 4 5 6; do w "$(printf '%x%x' $r $c)" "00"; done
done
for x in 09 19 29 39 49 59 69 1a 2a 3a 4a 5a 6a 0b 1b 2b 3b 4b 5b 6b 0c 1c 2c 3c 4c 5c 6c; do
    w "$x" "00"
done
rgb_off
sleep 0.5

# === ACT 1: RGB chase left to right (L5→L1) ===
for i in 5 4 3 2 1; do
    rgb_off
    led $i "00" "ff" "ff"  # cyan
    sleep 0.15
done
for i in 1 2 3 4 5; do
    rgb_off
    led $i "ff" "00" "ff"  # magenta
    sleep 0.15
done
for i in 5 4 3 2 1; do
    rgb_off
    led $i "ff" "ff" "00"  # yellow
    sleep 0.15
done
rgb_off
sleep 0.2

# === ACT 2: Pyramid build-up with orange RGB ===
rgb_all "ff" "40" "00"
for c in 1 2 3 4; do w "$(printf '0%x' $c)" "aa"; done
sleep 0.4
rgb_all "ff" "80" "00"
for c in 1 2 3 4; do w "$(printf '6%x' $c)" "aa"; w "$(printf '3%x' $c)" "aa"; done
sleep 0.4
rgb_all "ff" "ff" "00"
for c in 1 2 3 4; do
    for r in 1 2 4 5; do w "$(printf '%x%x' $r $c)" "aa"; done
done
sleep 0.6

# === ACT 3: Countdown 9→0 with rainbow RGB ===
for d in 9 8 7 6 5 4 3 2 1 0; do
    set_digit 1 $d; set_digit 2 $d; set_digit 3 $d; set_digit 4 $d
    case $d in
        9) rgb_all "ff" "00" "00" ;;
        8) rgb_all "ff" "40" "00" ;;
        7) rgb_all "ff" "80" "00" ;;
        6) rgb_all "ff" "ff" "00" ;;
        5) rgb_all "00" "ff" "00" ;;
        4) rgb_all "00" "ff" "80" ;;
        3) rgb_all "00" "ff" "ff" ;;
        2) rgb_all "00" "80" "ff" ;;
        1) rgb_all "40" "00" "ff" ;;
        0) rgb_all "ff" "00" "ff" ;;
    esac
    sleep 0.25
done
sleep 0.3

# === ACT 4: "1337" with blinking colon + green ===
set_digit 1 1; set_digit 2 3; set_digit 3 3; set_digit 4 7
rgb_all "00" "ff" "00"
for b in 1 2 3 4; do
    w "4a" "aa"; w "5a" "aa"; sleep 0.3
    w "4a" "00"; w "5a" "00"; sleep 0.3
done
sleep 0.2

# === ACT 5: Weekday cascade with rainbow LEDs ===
for c in 1 2 3 4; do for r in 0 1 2 3 4 5 6; do w "$(printf '%x%x' $r $c)" "00"; done; done
w "4a" "00"; w "5a" "00"

days="69 59 49 39 29 19 09"
n=1
for day in $days; do
    w "$day" "aa"
    case $n in
        1) led 1 "ff" "00" "00"; led 2 "ff" "40" "00"; led 3 "ff" "80" "00"; led 4 "ff" "ff" "00"; led 5 "00" "ff" "00" ;;
        2) led 1 "ff" "40" "00"; led 2 "ff" "80" "00"; led 3 "ff" "ff" "00"; led 4 "00" "ff" "00"; led 5 "00" "ff" "80" ;;
        3) led 1 "ff" "80" "00"; led 2 "ff" "ff" "00"; led 3 "00" "ff" "00"; led 4 "00" "ff" "80"; led 5 "00" "ff" "ff" ;;
        4) led 1 "ff" "ff" "00"; led 2 "00" "ff" "00"; led 3 "00" "ff" "80"; led 4 "00" "ff" "ff"; led 5 "00" "80" "ff" ;;
        5) led 1 "00" "ff" "00"; led 2 "00" "ff" "80"; led 3 "00" "ff" "ff"; led 4 "00" "80" "ff"; led 5 "40" "00" "ff" ;;
        6) led 1 "00" "ff" "80"; led 2 "00" "ff" "ff"; led 3 "00" "80" "ff"; led 4 "40" "00" "ff"; led 5 "ff" "00" "ff" ;;
        7) led 1 "00" "ff" "ff"; led 2 "00" "80" "ff"; led 3 "40" "00" "ff"; led 4 "ff" "00" "ff"; led 5 "ff" "00" "80" ;;
    esac
    n=$((n + 1))
    sleep 0.2
done
sleep 0.3
for day in $days; do w "$day" "00"; done

# === ACT 6: Weather icon parade with matching colors ===
w "5b" "aa"; rgb_all "ff" "ff" "00"; sleep 0.5; w "5b" "00"
w "6b" "aa"; rgb_all "60" "60" "60"; sleep 0.5; w "6b" "00"
w "1a" "aa"; rgb_all "00" "40" "ff"; sleep 0.5; w "1a" "00"
w "2b" "aa"; rgb_all "ff" "ff" "ff"; sleep 0.5; w "2b" "00"
w "1b" "aa"; rgb_all "00" "ff" "80"; sleep 0.5; w "1b" "00"
w "0b" "aa"; rgb_all "ff" "00" "00"; sleep 0.5; w "0b" "00"
sleep 0.2

# === ACT 7: Knight Rider scanner ===
rgb_off
for sweep in 1 2 3; do
    for i in 5 4 3 2 1; do
        rgb_off; led $i "ff" "00" "00"; sleep 0.08
    done
    for i in 2 3 4 5; do
        rgb_off; led $i "ff" "00" "00"; sleep 0.08
    done
done
rgb_off
sleep 0.2

# === ACT 8: Final — current time + breathing white ===
H=$(date +%H); M=$(date +%M); DOW=$(date +%u)
set_digit 1 "${H%${H#?}}"; set_digit 2 "${H#?}"
set_digit 3 "${M%${M#?}}"; set_digit 4 "${M#?}"
w "4a" "aa"; w "5a" "aa"

for x in 09 19 29 39 49 59 69; do w "$x" "00"; done
case $DOW in 1) w "59" "aa";; 2) w "49" "aa";; 3) w "39" "aa";; 4) w "29" "aa";; 5) w "19" "aa";; 6) w "09" "aa";; 7) w "69" "aa";; esac

for cycle in 1 2 3; do
    for b in 10 30 60 a0 ff; do rgb_all "$b" "$b" "$b"; sleep 0.06; done
    for b in a0 60 30 10 00; do rgb_all "$b" "$b" "$b"; sleep 0.06; done
done

rgb_all "30" "20" "08"
echo "Demo complete!"
