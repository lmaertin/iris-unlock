#!/bin/sh
# Calibrate ADC button thresholds on Iris
# Reads IIO ch2 (the actual button channel) and shows min/max/avg per button press.
# Run directly on the device: sh /tmp/calibrate_buttons.sh

ADC="/sys/bus/iio/devices/iio:device1/in_voltage2_raw"

sample_button() {
    name="$1"
    echo ""
    echo ">>> Press and HOLD  $name  then press Enter"
    read _
    min=99999; max=0; sum=0
    for i in $(seq 1 20); do
        v=$(cat "$ADC")
        [ "$v" -lt "$min" ] && min=$v
        [ "$v" -gt "$max" ] && max=$v
        sum=$((sum + v))
        usleep 50000
    done
    avg=$((sum / 20))
    echo "  $name: min=$min max=$max avg=$avg"
}

echo "=== Button ADC Calibration ==="
echo "Resting (no buttons)..."
sleep 1
min=99999; max=0; sum=0
for i in $(seq 1 40); do
    v=$(cat "$ADC")
    [ "$v" -lt "$min" ] && min=$v
    [ "$v" -gt "$max" ] && max=$v
    sum=$((sum + v))
    usleep 50000
done
avg=$((sum / 40))
echo "  REST: min=$min max=$max avg=$avg"

sample_button "VOL-"
sample_button "VOL+"
sample_button "ALARM/ACTION"
sample_button "POWER (top)"

echo ""
echo "=== Done ==="
