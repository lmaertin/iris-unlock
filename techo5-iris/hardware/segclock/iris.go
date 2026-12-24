//go:build iris

package segclock

import (
	"os"
	"sync"
)

// The Lenovo Smart Clock Essential (Iris, CD-4N342Y) has an IS31FL3279 at I2C 0x34 that drives
// both the 7-segment clock and 5 RGB LEDs. The kernel exposes it as /dev/LED_Display_cdev,
// written with 2-byte commands {register, brightness}. The register encodes row (segment) in the
// upper nibble and column (position) in the lower: register = row<<4 | column.
//
// Clock digits use columns 1–4, rows 0–6 mapping to segments g,f,e,d,c,b,a:
//   row 0 = g (middle), row 1 = f (top-left), row 2 = e (bottom-left),
//   row 3 = d (bottom), row 4 = c (bottom-right), row 5 = b (top-right), row 6 = a (top)
//
// The colon is at registers 0x4a and 0x5a. The alarm dot is at 0x6a. The readout also has
// weekday indicators (column 9), weather icons (column 0xb), temperature digits (columns 7–8
// plus column 0xc for units), and humidity (columns 5–6), but the clock feature uses only the
// four time digits and the colon.

const irisDevPath = "/dev/LED_Display_cdev"

// irisSegOrder maps techo5's segment bits (a=0 to g=6) to IS31FL3279 rows.
// techo5 font: bit 0=a(top), 1=b(top-right), 2=c(bot-right), 3=d(bot), 4=e(bot-left), 5=f(top-left), 6=g(mid)
// IS31FL3279:  row 6=a(top), 5=b(top-right), 4=c(bot-right), 3=d(bot), 2=e(bot-left), 1=f(top-left), 0=g(mid)
var irisSegOrder = [7]byte{6, 5, 4, 3, 2, 1, 0} // techo5 bit index → IS31FL3279 row

// irisDigitCols maps digit position 0–3 to IS31FL3279 column.
var irisDigitCols = [Digits]byte{1, 2, 3, 4}

// irisClock drives the Iris display through /dev/LED_Display_cdev.
type irisClock struct {
	mu   sync.Mutex
	last *Face
	// level is the current brightness, 0x00–0xff.
	level byte
}

// findIris returns a Clock backed by the IS31FL3279 cdev, or nil if the device is absent.
func findIris() *Clock {
	if _, err := os.Stat(irisDevPath); err != nil {
		return nil
	}
	ic := &irisClock{level: 0xaa}
	// Initialize the display controller.
	ic.init()
	return &Clock{alt: ic}
}

func (ic *irisClock) init() {
	// Enable display columns used by the clock.
	irisWrite(0x4f, 0xaa)
	irisWrite(0x5f, 0xaa)
	irisWrite(0x8f, 0xaa)
}

func irisWrite(reg, val byte) error {
	return os.WriteFile(irisDevPath, []byte{reg, val}, 0o644)
}

// showFace renders a Face on the Iris display.
func (ic *irisClock) showFace(f Face, level byte) error {
	ic.mu.Lock()
	defer ic.mu.Unlock()
	ic.level = level

	text := []rune(f.Text)
	if len(text) > Digits {
		text = text[len(text)-Digits:]
	}

	// Clear all 4 digit columns first.
	for _, col := range irisDigitCols {
		for row := byte(0); row <= 6; row++ {
			irisWrite(row<<4|col, 0x00)
		}
	}

	// Write active segments.
	for i, r := range text {
		col := irisDigitCols[Digits-len(text)+i]
		segs := font[r]
		for s := range 7 {
			if segs&(1<<s) != 0 {
				row := irisSegOrder[s]
				irisWrite(row<<4|col, level)
			}
		}
	}

	// Colon.
	if f.Colon {
		irisWrite(0x4a, level)
		irisWrite(0x5a, level)
	} else {
		irisWrite(0x4a, 0x00)
		irisWrite(0x5a, 0x00)
	}

	// Alarm dot (lower right indicator).
	if f.Alarm {
		irisWrite(0x6a, level)
	} else {
		irisWrite(0x6a, 0x00)
	}

	ic.last = &f
	return nil
}

// show renders a raw LP5036-style Frame by reverse-engineering the Face from the known LED id
// layout and rendering it on the Iris display.
func (ic *irisClock) show(f Frame) error {
	allDark := true
	for _, v := range f {
		if v != 0 {
			allDark = false
			break
		}
	}
	if allDark {
		return ic.off()
	}

	var level byte
	text := make([]rune, Digits)
	for d := range Digits {
		at := digitIDs[d]
		var segs uint8
		for s := range 7 {
			if f[at+s] > 0 {
				segs |= 1 << s
				if f[at+s] > level {
					level = f[at+s]
				}
			}
		}
		found := false
		for r, bits := range font {
			if bits == segs {
				text[d] = r
				found = true
				break
			}
		}
		if !found {
			text[d] = ' '
		}
	}
	face := Face{
		Text:  string(text),
		Colon: f[colonIDs[0]] > 0 || f[colonIDs[1]] > 0,
		Alarm: f[AlarmDot] > 0,
		Timer: f[TimerDot] > 0,
	}
	if level == 0 {
		level = 0xaa
	}
	return ic.showFace(face, level)
}

// off darkens the entire clock area.
func (ic *irisClock) off() error {
	for _, col := range irisDigitCols {
		for row := byte(0); row <= 6; row++ {
			irisWrite(row<<4|col, 0x00)
		}
	}
	irisWrite(0x4a, 0x00)
	irisWrite(0x5a, 0x00)
	irisWrite(0x6a, 0x00)
	ic.last = nil
	return nil
}
