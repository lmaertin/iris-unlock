//go:build dot && iris

package privacy

import "time"

// The Iris has no hardware mute line. The mute button is an evdev key (mc3416_input, key 473) and
// the microphone cut is software-only, like the Echo Spot / panel devices.
type irisMute struct{}

func (irisMute) Get() (bool, error)           { return softwareCut.Load(), nil }
func (irisMute) Set(muted bool) error         { softwareCut.Store(muted); return nil }
func (m irisMute) Toggle() (bool, error)      { was, _ := m.Get(); m.Set(!was); return !was, nil }
func (irisMute) HardwareActs(bool) bool       { return false }
func (irisMute) heldByTheDaemon()             {}
func (irisMute) Lag() time.Duration           { return 0 }

func platformMute() (Mute, error) { return irisMute{}, nil }

type irisNoLED struct{}

func (irisNoLED) SetBright(bool) error   { return nil }
func (irisNoLED) Bright() (bool, error)  { return false, nil }

func platformLight() (LED, error) { return irisNoLED{}, nil }

func seedSoftwareCut(bool) {}
