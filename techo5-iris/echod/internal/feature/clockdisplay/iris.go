//go:build iris

package clockdisplay

import (
	"strings"
	"time"

	"github.com/HuskerMinion/techo5/echod/internal/config"
	"github.com/HuskerMinion/techo5/echod/internal/feature/home"
	"github.com/HuskerMinion/techo5/echod/internal/hardware/segclock"
)

// irisWeather fills the Iris-only Face fields from the current weather and time.
func irisWeather(f *segclock.Face, now time.Time) {
	// Weekday: time.Monday=1 .. time.Sunday=7, display rows 0=Mon .. 6=Sun.
	f.Weekday = int(now.Weekday())
	if f.Weekday == 0 { // Sunday
		f.Weekday = 6
	} else {
		f.Weekday-- // Monday=0 .. Saturday=5
	}

	w := home.Get().Weather()
	if w.Temp == "" && w.Condition == "" {
		return
	}

	// Temperature: strip the trailing "°" and any decimal, keep up to 2 digits.
	if t := w.Temp; t != "" {
		t = strings.TrimSuffix(t, "°")
		if dot := strings.Index(t, "."); dot >= 0 {
			t = t[:dot]
		}
		t = strings.TrimLeft(t, "-")
		if len(t) > 2 {
			t = t[len(t)-2:]
		}
		f.Temperature = t
		f.Celsius = !config.Get().Home.Fahrenheit()
	}

	// Humidity: strip the trailing "%", keep digits.
	if h := w.Humidity; h != "" {
		h = strings.TrimSuffix(h, "%")
		if len(h) > 2 {
			h = h[len(h)-2:]
		}
		f.Humidity = h
	}

	f.WeatherIcon = segclock.WeatherIconFor(w.Condition)
}
