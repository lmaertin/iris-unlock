//go:build dot && iris

package speaker

import (
	"math"
	"os"
	"strings"
	"time"

	"github.com/HuskerMinion/techo5/echod/internal/config"
	"github.com/HuskerMinion/techo5/echod/internal/lib/asp"
)

// Output is one of the device's audio outputs.
type Output string

const (
	OutputSpeaker   Output = "speaker"
	OutputHeadphone Output = "headphone"
	OutputBoth      Output = "both"
)

// The Iris uses an ESMT AD82128 (sn5805 driver) on I2C bus 0 at 0x2d for its speaker.
// The ALSA card is AML-AUGESOUND with TDM-C playback on device 0.
// The amp needs to be moved from Deep Sleep to Play over I2C before audio comes out (amp_iris.go).
var initSequence []kctl
var pathSequence = map[Output][]kctl{
	OutputSpeaker: {},
}
var headphoneOff []kctl

func init() {
	hissingAmp = func() bool { return false }
	toneCeilingStep = func() int { return 0 }
	topLimitStep = func() int { return 0 }
	tuningDirs = []string{"/rom/tuning", "/tmp/tuning", "/data/tuning", asp.StoreVendorDir, asp.VendorDir}
}

const jackState = ""
const jackPoll = 500 * time.Millisecond

func DetectOutput() Output { return OutputSpeaker }

const VolumeSteps = config.VolumeSteps

var volumeCurves = map[Output][VolumeSteps + 1]float64{
	OutputSpeaker: {
		-90, -33, -30, -26, -25, -23, -21, -19, -17, -16,
		-14, -13, -12, -10, -9, -8, -7, -5, -5, -4,
		-4, -4, -4, -3, -3, -3, -3, -3, -2, -1, 0,
	},
}

const mute = -90

func gainForStep(out Output, step int) float32 {
	curve, ok := volumeCurves[out]
	if !ok {
		curve = volumeCurves[OutputSpeaker]
	}
	step = max(0, min(step, VolumeSteps))
	db := curve[step]
	if db <= mute {
		return 0
	}
	return float32(math.Pow(10, db/20))
}

const (
	period  = 1024
	periods = 4
)

const DRAMHold = ""
const startFull = false
var softRef = false
var openSequence []kctl
const MediaService = "media"
const AmpSwitch = ""
var MuteSwitch = ""
var idleGate *ampGate

const mayHaveTAS5805M = true
const OutputBoost = 1.0
const DriverTuning = true

var tuningSet = &asp.Set{
	Name: "iris",
	EQ:   []asp.Bucket{{1.0, "EQ_100.cfg"}},
	MBCL: "MBCL.cfg",
	Taps: 1024,
}
var firstCurves = map[string][VolumeSteps + 1]float64{}
var builtinMusicRows = map[string][VolumeSteps + 1]int{}
const HasJack = false
const HasBoth = false
const gainOnPath = false

func withSpeakerGain(seq []kctl, out Output, db int) []kctl { return seq }
func speakerGainControls(db int) []kctl { return nil }

const (
	PlaybackDevice = 0
	hwRate         = Rate
	hwTrimDB       = 0.0
	hwBits         = Bits
)

func ownVolumeTable() bool { return false }

func DetectHeadphone() bool {
	if jackState == "" {
		return false
	}
	b, err := os.ReadFile(jackState)
	if err != nil || strings.TrimSpace(string(b)) == "0" {
		return false
	}
	return true
}
