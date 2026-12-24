//go:build dot && iris

package speaker

import (
	"errors"
	"fmt"
	"log/slog"
	"time"

	"github.com/HuskerMinion/techo5/echod/internal/lib/i2c"
)

const (
	irisAmpBus  = 0
	irisAmpAddr = 0x2d

	ampPage      = 0x00
	ampBook      = 0x7f
	ampCtrl2     = 0x03
	ampPowerState = 0x68

	ampStateMask = 0x03
	ampDeepSleep = 0x00
	ampHiZ       = 0x02
	ampPlay      = 0x03

	ampHiZPause = 10 * time.Millisecond
	ampPlayWait = 200 * time.Millisecond
	ampPoll     = 10 * time.Millisecond

	// irisPlayState is what the AD82128/SN5805 reports in POWER_STATE (reg 0x68) when playing.
	// Unlike the TAS5805M (which mirrors CTRL_STATE's 0x03), this chip reports 0x01.
	irisPlayState = 0x01
)

type ampRegs interface {
	ReadReg(reg uint8) (uint8, error)
	WriteReg(reg, val uint8) error
}

type irisAmp struct{}

func (irisAmp) set(play bool) error {
	b, err := i2c.Open(irisAmpBus, irisAmpAddr, true)
	if err != nil {
		return fmt.Errorf("iris amp open: %w", err)
	}
	defer b.Close()
	return irisSetState(b, play)
}

func irisSetState(b ampRegs, play bool) error {
	ctrl, err := b.ReadReg(ampCtrl2)
	if err != nil {
		return err
	}
	want := uint8(ampDeepSleep)
	if play {
		want = ampPlay
	}
	if ctrl&ampStateMask == want {
		return nil
	}
	rest := ctrl &^ ampStateMask
	if err := b.WriteReg(ampCtrl2, rest|ampHiZ); err != nil {
		return err
	}
	time.Sleep(ampHiZPause)
	if err := b.WriteReg(ampCtrl2, rest|want); err != nil {
		return err
	}
	if !play {
		return nil
	}
	for waited := time.Duration(0); ; waited += ampPoll {
		s, err := b.ReadReg(ampPowerState)
		if err == nil && s == irisPlayState {
			return nil
		}
		if waited >= ampPlayWait {
			return fmt.Errorf("iris amp did not reach Play: POWER_STATE %#02x (%v)", s, err)
		}
		time.Sleep(ampPoll)
	}
}

func init() {
	idleGate = &ampGate{state: irisAmp{}}
	if err := irisAmpInit(); err != nil {
		slog.Warn("iris amp init failed", "err", err)
	}
}

func irisAmpInit() error {
	b, err := i2c.Open(irisAmpBus, irisAmpAddr, true)
	if err != nil {
		return err
	}
	defer b.Close()
	ctrl, err := b.ReadReg(ampCtrl2)
	if err != nil {
		return err
	}
	if ctrl&ampStateMask == ampPlay {
		return nil
	}
	rest := ctrl &^ ampStateMask
	if err := b.WriteReg(ampCtrl2, rest|ampHiZ); err != nil {
		return err
	}
	time.Sleep(ampHiZPause)
	if err := b.WriteReg(ampCtrl2, rest|ampPlay); err != nil {
		return err
	}
	for waited := time.Duration(0); ; waited += ampPoll {
		s, err := b.ReadReg(ampPowerState)
		if err == nil && s == irisPlayState {
			slog.Info("iris amp ready", "addr", fmt.Sprintf("%#02x", irisAmpAddr))
			return nil
		}
		if waited >= ampPlayWait {
			return errors.New("amp did not reach Play state")
		}
		time.Sleep(ampPoll)
	}
}
