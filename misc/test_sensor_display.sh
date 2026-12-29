#!/bin/sh
# test_sensor_display.sh — Shows STK3311 ALS (lux) and PS (proximity) on the Iris 7-segment display.
#
# Left 4 digits (clock area, columns 1-4): ALS raw value (0-65535)
# Right 2 digits (humidity area, columns 5-6): PS raw value (0-99)
# All other symbols (colon, AM/PM, weekday, weather, temp, alarm) are off.
#
# Usage: ./test_sensor_display.sh          (runs until Ctrl-C)
#        ./test_sensor_display.sh once      (single reading, then exit)

DEV="/dev/LED_Display_cdev"
I2C_BUS=1
SENSOR_ADDR=0x48
BRIGHTNESS=0xaa

# IS31FL3279 register = row<<4 | column
# Rows 0-6 = segments g,f,e,d,c,b,a
# Columns: 1-4 = clock digits, 5-6 = humidity, 7-8 = temp, 9 = weekday, 0xb = weather, 0xc = unit

# 7-segment font: each digit maps to which rows to light
# Segment layout:  a=top(row6), b=top-right(row5), c=bot-right(row4),
#                  d=bot(row3), e=bot-left(row2), f=top-left(row1), g=mid(row0)
#
#  aaa
# f   b
#  ggg
# e   c
#  ddd

seg_rows_0="6 5 4 3 2 1"      # a b c d e f
seg_rows_1="5 4"               # b c
seg_rows_2="6 5 3 2 0"         # a b d e g
seg_rows_3="6 5 4 3 0"         # a b c d g
seg_rows_4="5 4 1 0"           # b c f g
seg_rows_5="6 4 3 1 0"         # a c d f g
seg_rows_6="6 4 3 2 1 0"       # a c d e f g
seg_rows_7="6 5 4"             # a b c
seg_rows_8="6 5 4 3 2 1 0"     # a b c d e f g
seg_rows_9="6 5 4 3 1 0"       # a b c d f g
seg_rows_dash="0"              # g (minus sign)
seg_rows_blank=""               # nothing

get_seg_rows() {
    case "$1" in
        0) echo "$seg_rows_0" ;;
        1) echo "$seg_rows_1" ;;
        2) echo "$seg_rows_2" ;;
        3) echo "$seg_rows_3" ;;
        4) echo "$seg_rows_4" ;;
        5) echo "$seg_rows_5" ;;
        6) echo "$seg_rows_6" ;;
        7) echo "$seg_rows_7" ;;
        8) echo "$seg_rows_8" ;;
        9) echo "$seg_rows_9" ;;
        -) echo "$seg_rows_dash" ;;
        *) echo "$seg_rows_blank" ;;
    esac
}

# Write a single register/value pair to the display
dw() {
    printf "\\x$(printf '%02x' "$1")\\x$(printf '%02x' "$2")" > "$DEV"
}

# Clear entire display
clear_display() {
    for col in 1 2 3 4 5 6 7 8 9 10 11 12; do
        for row in 0 1 2 3 4 5 6; do
            reg=$(( (row << 4) | col ))
            dw $reg 0x00
        done
    done
    # Clear special registers
    for reg in 0x1a 0x2a 0x3a 0x4a 0x5a 0x6a; do
        dw $reg 0x00
    done
}

# Write a digit to a column
# $1 = digit char (0-9, -, space)
# $2 = column number
write_digit() {
    local digit="$1"
    local col="$2"
    # Clear column first
    for row in 0 1 2 3 4 5 6; do
        dw $(( (row << 4) | col )) 0x00
    done
    # Light active segments
    for row in $(get_seg_rows "$digit"); do
        dw $(( (row << 4) | col )) $BRIGHTNESS
    done
}

# Write a number to 4 columns (left-aligned with leading blanks)
# $1 = number, $2-$5 = columns
write_4digit() {
    local num="$1"
    local c1="$2" c2="$3" c3="$4" c4="$5"

    local d4=$((num % 10))
    local d3=$(( (num / 10) % 10 ))
    local d2=$(( (num / 100) % 10 ))
    local d1=$(( (num / 1000) % 10 ))

    if [ "$num" -ge 1000 ]; then
        write_digit $d1 $c1
    else
        write_digit " " $c1
    fi
    if [ "$num" -ge 100 ]; then
        write_digit $d2 $c2
    else
        write_digit " " $c2
    fi
    if [ "$num" -ge 10 ]; then
        write_digit $d3 $c3
    else
        write_digit " " $c3
    fi
    write_digit $d4 $c4
}

# Write a number to 2 columns
write_2digit() {
    local num="$1"
    local c1="$2" c2="$3"

    local d2=$((num % 10))
    local d1=$(( (num / 10) % 10 ))

    if [ "$num" -ge 10 ]; then
        write_digit $d1 $c1
    else
        write_digit " " $c1
    fi
    write_digit $d2 $c2
}

# Read STK3311 sensor values via I2C
read_sensors() {
    als_msb=$(i2cget -y $I2C_BUS $SENSOR_ADDR 0x13 2>/dev/null)
    als_lsb=$(i2cget -y $I2C_BUS $SENSOR_ADDR 0x14 2>/dev/null)
    ps_msb=$(i2cget -y $I2C_BUS $SENSOR_ADDR 0x11 2>/dev/null)
    ps_lsb=$(i2cget -y $I2C_BUS $SENSOR_ADDR 0x12 2>/dev/null)

    als_msb=${als_msb:-0x00}
    als_lsb=${als_lsb:-0x00}
    ps_msb=${ps_msb:-0x00}
    ps_lsb=${ps_lsb:-0x00}

    ALS=$(( (als_msb << 8) | als_lsb ))
    PS=$(( (ps_msb << 8) | ps_lsb ))
}

# Enable display
enable_display() {
    dw 0x4f 0xaa
    dw 0x5f 0xaa
    dw 0x8f 0xaa
}

# --- Main ---

trap 'clear_display; enable_display; echo "Done."; exit 0' INT TERM

echo "Sensor Display Test — ALS (cols 1-4) | PS (cols 5-6)"
echo "Press Ctrl-C to stop"
echo ""

clear_display
enable_display

if [ "$1" = "once" ]; then
    read_sensors
    echo "ALS=$ALS  PS=$PS"
    write_4digit $ALS 1 2 3 4
    write_2digit $PS 5 6
    exit 0
fi

while true; do
    read_sensors
    printf "\rALS=%5d  PS=%5d" "$ALS" "$PS"
    write_4digit $ALS 1 2 3 4

    # Clamp PS to 99 for 2-digit display
    ps_disp=$PS
    [ $ps_disp -gt 99 ] && ps_disp=99
    write_2digit $ps_disp 5 6

    sleep 1
done
