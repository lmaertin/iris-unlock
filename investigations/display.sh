#!/bin/sh
# display.sh — Lenovo Smart Clock Essential (Alexa) LED Display Controller
# IS31FL3279 via /dev/LED_Display_cdev
# Protocol: 2-byte writes {register, brightness} — 0x00=off, 0xaa=on, 0xff=max
# Register encoding: upper nibble = row (segment), lower nibble = column (position)

DEV="/dev/LED_Display_cdev"
BRIGHT="\xaa"

# --- Low-level helpers ---

wreg() {
    printf "\\x${1}\\x${2}" > "$DEV"
}

reg_on() {
    wreg "$1" "aa"
}

reg_off() {
    wreg "$1" "00"
}

# --- Display init/clear ---

display_init() {
    wreg "4f" "aa"
    wreg "5f" "aa"
    wreg "8f" "aa"
}

display_clear() {
    local col row reg
    for col in 1 2 3 4 5 6 7 8; do
        for row in 0 1 2 3 4 5 6; do
            reg=$(printf "%x%x" "$row" "$col")
            reg_off "$reg"
        done
    done
    # Colon
    reg_off "4a"; reg_off "5a"
    # Weekdays
    for reg in 09 19 29 39 49 59 69; do reg_off "$reg"; done
    # Indicators
    for reg in 1a 2a 3a 6a; do reg_off "$reg"; done
    # Icons
    for reg in 0b 1b 2b 3b 4b 5b 6b; do reg_off "$reg"; done
    # Units
    for reg in 0c 1c 2c 3c 4c 5c 6c; do reg_off "$reg"; done
}

# --- 7-Segment digit writer ---
# Rows: 0=g(mid) 1=f(top-left) 2=e(bot-left) 3=d(bot) 4=c(bot-right) 5=b(top-right) 6=a(top)

_digit_segments() {
    case $1 in
        0) echo "1 2 3 4 5 6" ;;
        1) echo "4 5" ;;
        2) echo "0 2 3 5 6" ;;
        3) echo "0 3 4 5 6" ;;
        4) echo "0 1 4 5" ;;
        5) echo "0 1 3 4 6" ;;
        6) echo "0 1 2 3 4 6" ;;
        7) echo "4 5 6" ;;
        8) echo "0 1 2 3 4 5 6" ;;
        9) echo "0 1 3 4 5 6" ;;
        -) echo "0" ;;  # minus = only middle segment
        *) ;;  # blank
    esac
}

# Write a digit (0-9, "-", or " " for blank) to a column (1-8)
write_digit() {
    local col=$1 digit=$2 row reg
    # Clear column first
    for row in 0 1 2 3 4 5 6; do
        reg=$(printf "%x%x" "$row" "$col")
        reg_off "$reg"
    done
    # Set active segments
    for row in $(_digit_segments "$digit"); do
        reg=$(printf "%x%x" "$row" "$col")
        reg_on "$reg"
    done
}

# --- Colon ---

colon_on()  { reg_on "4a"; reg_on "5a"; }
colon_off() { reg_off "4a"; reg_off "5a"; }

# --- Time display (24h) ---
# Usage: show_time [HH:MM]  (default: current device time)

show_time() {
    local t="${1:-$(date +%H:%M)}"
    local h="${t%%:*}"
    local m="${t##*:}"
    write_digit 1 "${h%${h#?}}"
    write_digit 2 "${h#?}"
    write_digit 3 "${m%${m#?}}"
    write_digit 4 "${m#?}"
    colon_on
}

# --- Weekday ---
# Usage: show_weekday [1-7]  (1=Mon..7=Sun, default: current)

show_weekday() {
    local dow="${1:-$(date +%u)}"
    # Clear all weekdays first
    for reg in 09 19 29 39 49 59 69; do reg_off "$reg"; done
    case $dow in
        1) reg_on "59" ;;  # Mon
        2) reg_on "49" ;;  # Tue
        3) reg_on "39" ;;  # Wed
        4) reg_on "29" ;;  # Thu
        5) reg_on "19" ;;  # Fri
        6) reg_on "09" ;;  # Sat
        7) reg_on "69" ;;  # Sun
    esac
}

# --- AM/PM ---

show_am() { reg_off "2a"; reg_on "3a"; }
show_pm() { reg_off "3a"; reg_on "2a"; }
hide_ampm() { reg_off "2a"; reg_off "3a"; }

# --- Alarm icon ---

alarm_on()  { reg_on "6a"; }
alarm_off() { reg_off "6a"; }

# --- Weather icons ---
# Usage: show_weather_icon <name>
# Names: sun, cloudy, snow, rain, wind, house, menu, warning

show_weather_icon() {
    # Clear all icons
    for reg in 0b 1b 2b 3b 4b 5b 6b 1a; do reg_off "$reg"; done
    case $1 in
        sun)     reg_on "5b" ;;
        cloudy)  reg_on "6b" ;;
        snow)    reg_on "2b" ;;
        rain)    reg_on "1a" ;;  # rain+thunder, col 0xa
        wind)    reg_on "1b" ;;
        house)   reg_on "3b" ;;
        menu)    reg_on "4b" ;;
        warning) reg_on "0b" ;;
        all)     for reg in 0b 1b 2b 3b 4b 5b 6b 1a; do reg_on "$reg"; done ;;
    esac
}

# --- Temperature display ---
# Usage: show_temp <value> [C|F]  (e.g. show_temp -3 C)

show_temp() {
    local val=$1 unit=${2:-C}
    local neg=0 hundreds=0 tens ones

    # Handle negative
    if [ "$val" -lt 0 ] 2>/dev/null; then
        neg=1
        val=$(( -val ))
    fi

    hundreds=$((val / 100))
    tens=$(( (val % 100) / 10 ))
    ones=$((val % 10))

    # Minus sign
    if [ "$neg" -eq 1 ]; then reg_on "5c"; else reg_off "5c"; fi

    # Hundreds "1" (only 0 or 1 possible)
    if [ "$hundreds" -ge 1 ]; then
        reg_on "3c"  # bottom segment
        reg_on "4c"  # top segment
    else
        reg_off "3c"
        reg_off "4c"
    fi

    # Tens digit (col 7) — blank if 0 and no hundreds
    if [ "$hundreds" -eq 0 ] && [ "$tens" -eq 0 ]; then
        write_digit 7 " "
    else
        write_digit 7 "$tens"
    fi

    # Ones digit (col 8)
    write_digit 8 "$ones"

    # Unit
    reg_off "1c"; reg_off "2c"
    case $unit in
        C|c) reg_on "1c" ;;
        F|f) reg_on "2c" ;;
    esac
}

# --- Humidity display ---
# Usage: show_humidity <value>  (0-99)

show_humidity() {
    local val=$1
    local tens=$((val / 10))
    local ones=$((val % 10))

    if [ "$tens" -eq 0 ]; then
        write_digit 5 " "
    else
        write_digit 5 "$tens"
    fi
    write_digit 6 "$ones"

    # % symbol
    reg_on "6c"
}

# --- dB indicator ---

db_on()  { reg_on "0c"; }
db_off() { reg_off "0c"; }

# --- RGB LED (5 LEDs, via cdev registers) ---
# LED mapping: L1=right, L5=left
# Cols: d=Red, e=Green, f=Blue. Rows 0-4 = LED 1-5.
# NOTE: 0x4f = LED5 Blue AND display init! Skipped for safety.
#
# Usage: rgb_led <1-5> <R> <G> <B>  (single LED, values 0-255)
#    or: rgb_color <R> <G> <B>      (all 5 same color)
#    or: rgb_off

rgb_led() {
    local l=$1 r=$(printf '%02x' $2) g=$(printf '%02x' $3) b=$(printf '%02x' $4)
    case $l in
        1) wreg "0d" "$r"; wreg "0e" "$g"; wreg "0f" "$b" ;;
        2) wreg "1d" "$r"; wreg "1e" "$g"; wreg "1f" "$b" ;;
        3) wreg "2d" "$r"; wreg "2e" "$g"; wreg "2f" "$b" ;;
        4) wreg "3d" "$r"; wreg "3e" "$g"; wreg "3f" "$b" ;;
        5) wreg "4d" "$r"; wreg "4e" "$g" ;;
    esac
}

rgb_color() {
    local i
    for i in 1 2 3 4 5; do rgb_led $i "$1" "$2" "$3"; done
}

rgb_off() {
    rgb_color 0 0 0
}

# --- Kill display services (must run before taking control) ---

kill_display_services() {
    killall -9 tonlymain_Lv1.sh 2>/dev/null
    sleep 0.5
    killall -9 ledscreen ledmngr 2>/dev/null
    killall -9 SampleApp 2>/dev/null
    sleep 0.3
}

# --- Full clock display ---
# Usage: show_clock [-t HH:MM] [-d 1-7] [-w sun|cloudy|...] [-T -3] [-u C|F] [-h 65]

show_clock() {
    local time="" dow="" weather="" temp="" unit="C" humidity=""

    while [ $# -gt 0 ]; do
        case $1 in
            -t) time=$2; shift ;;
            -d) dow=$2; shift ;;
            -w) weather=$2; shift ;;
            -T) temp=$2; shift ;;
            -u) unit=$2; shift ;;
            -h) humidity=$2; shift ;;
        esac
        shift
    done

    display_clear
    show_time "$time"
    show_weekday "$dow"
    [ -n "$weather" ] && show_weather_icon "$weather"
    [ -n "$temp" ] && show_temp "$temp" "$unit"
    [ -n "$humidity" ] && show_humidity "$humidity"
}

# --- Main ---

case $1 in
    init)    display_init ;;
    clear)   display_clear ;;
    kill)    kill_display_services ;;
    time)    show_time "$2" ;;
    weekday) show_weekday "$2" ;;
    alarm)   [ "$2" = "off" ] && alarm_off || alarm_on ;;
    am)      show_am ;;
    pm)      show_pm ;;
    weather) show_weather_icon "$2" ;;
    temp)    show_temp "$2" "$3" ;;
    humidity) show_humidity "$2" ;;
    colon)   [ "$2" = "off" ] && colon_off || colon_on ;;
    db)      [ "$2" = "off" ] && db_off || db_on ;;
    rgb)     shift; rgb_color "$@" ;;
    rgb_led) shift; rgb_led "$@" ;;
    rgb_off) rgb_off ;;
    digit)   write_digit "$2" "$3" ;;
    clock)   shift; show_clock "$@" ;;
    demo)
        display_init
        sleep 0.3
        display_clear
        show_time
        show_weekday
        show_weather_icon sun
        show_temp 22 C
        show_humidity 55
        ;;
    *)
        echo "Usage: display.sh <command> [args]"
        echo ""
        echo "Commands:"
        echo "  init              Initialize display"
        echo "  clear             Clear all segments"
        echo "  kill              Kill display services (run first!)"
        echo "  time [HH:MM]      Show time (default: now)"
        echo "  weekday [1-7]     Show weekday (1=Mon, default: today)"
        echo "  alarm [off]       Alarm icon on/off"
        echo "  am / pm           Show AM or PM"
        echo "  weather <icon>    sun|cloudy|snow|rain|wind|house|menu|warning|all"
        echo "  temp <val> [C|F]  Temperature (-188..188)"
        echo "  humidity <val>    Humidity 0-99 %"
        echo "  colon [off]       Colon on/off"
        echo "  db [off]          dB indicator on/off"
        echo "  rgb <R> <G> <B>   RGB LED color (0-255)"
        echo "  rgb_off           RGB LED off"
        echo "  digit <col> <d>   Write digit d at column col"
        echo "  clock [-t HH:MM] [-d DOW] [-w icon] [-T temp] [-u C|F] [-h hum]"
        echo "  demo              Full demo with current time"
        ;;
esac
