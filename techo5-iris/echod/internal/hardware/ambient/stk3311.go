//go:build !dot

package ambient

import (
	"fmt"
	"log/slog"
	"time"

	"github.com/HuskerMinion/techo5/echod/internal/lib/i2c"
)

// The Iris's light sensor: a Sensortek STK3311 ambient light and proximity sensor at 0x48 on
// I2C1 (the AO bus). The kernel has an IIO driver loaded for it, but on this unit both the IIO
// and the kernel's /dev/Lsensor char device return 0 — something the stock lpsensor daemon
// reports too. This driver reads the sensor directly over I2C, initialising it from scratch.
const (
	stkBus  = 1
	stkAddr = 0x48

	stkState   = 0x00 // bit 1: ALS enable, bit 0: PS enable
	stkPSCtrl  = 0x01
	stkALSCtrl = 0x02 // gain (bits 5..4), integration time
	stkLEDCtrl = 0x03
	stkWait    = 0x05
	stkFlag    = 0x10 // bit 2: ALS interrupt, bit 0: ALS data ready
	stkData0   = 0x13 // ALS data: low byte
	stkData1   = 0x14 // ALS data: high byte
	stkPDID    = 0x3E // part ID: 0x12 or 0x13 for STK3311

	stkALSOn = 0x02
	stkReset = 0x00
	// gain x1 (bits 5..4 = 00), IT 100ms
	stkALSGain1 = 0x00
	// gain x4
	stkALSGain4 = 0x10
	// gain x16
	stkALSGain16 = 0x20
	// gain x64
	stkALSGain64 = 0x30
)

type stk3311 struct {
	bus  *i2c.Bus
	gain float64
}

func openSTK3311() (*stk3311, error) {
	bus, err := i2c.Open(stkBus, stkAddr, false)
	if err != nil {
		return nil, err
	}
	fail := func(what string, err error) (*stk3311, error) {
		bus.Close()
		return nil, fmt.Errorf("stk3311: %s: %w", what, err)
	}
	id, err := bus.ReadReg(stkPDID)
	if err != nil {
		return fail("reading the part id", err)
	}
	if id != 0x12 && id != 0x13 {
		bus.Close()
		return nil, fmt.Errorf("stk3311: part id %#02x is not an STK3311", id)
	}
	// Reset the sensor: write 0 to state, then configure ALS.
	if err := bus.WriteReg(stkState, stkReset); err != nil {
		return fail("resetting", err)
	}
	time.Sleep(10 * time.Millisecond)
	// Set ALS gain x4 for indoor lighting.
	if err := bus.WriteReg(stkALSCtrl, stkALSGain4); err != nil {
		return fail("setting the gain", err)
	}
	// Enable ALS only.
	if err := bus.WriteReg(stkState, stkALSOn); err != nil {
		return fail("enabling ALS", err)
	}
	time.Sleep(200 * time.Millisecond)
	return &stk3311{bus: bus, gain: 4}, nil
}

func (s *stk3311) sample() (float64, bool, error) {
	lo, err := s.bus.ReadReg(stkData0)
	if err != nil {
		return 0, false, err
	}
	hi, err := s.bus.ReadReg(stkData1)
	if err != nil {
		return 0, false, err
	}
	raw := int(hi)<<8 | int(lo)
	lux := stkLux(raw, s.gain)
	return lux, true, nil
}

// stkLux converts the raw ALS count to lux. The STK3311 datasheet formula for gain x1, 100ms IT:
// Lux = count * 0.147. For other gains, divide by the gain factor.
func stkLux(raw int, gain float64) float64 {
	if raw == 0 {
		return 0
	}
	return float64(raw) * 0.147 / gain
}

func (s *stk3311) close() error {
	if err := s.bus.WriteReg(stkState, stkReset); err != nil {
		slog.Debug("stk3311: could not disable", "err", err)
	}
	return s.bus.Close()
}

func (s *Sensor) startSTK3311() error {
	l, err := openSTK3311()
	if err != nil {
		return fmt.Errorf("ambient: %w", err)
	}
	s.mu.Lock()
	s.poll = l
	s.mu.Unlock()
	lux, _, _ := l.sample()
	slog.Info("light sensor on", "device", fmt.Sprintf("/dev/i2c-%d 0x%02x", stkBus, stkAddr), "period", period, "lux", lux)
	return nil
}
