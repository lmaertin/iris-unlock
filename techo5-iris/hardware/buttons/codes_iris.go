//go:build dot && iris

package buttons

import "time"

// longHoldAfter is how long the action button is held to start Bluetooth pairing.
const longHoldAfter = 5 * time.Second

// codes are the Iris's four physical buttons:
//   vol- (KEY_VOLUMEDOWN 114) and vol+ (KEY_VOLUMEUP 115) on adc_keypad,
//   mic mute (custom key 473) on mc3416_input (accelerometer tap),
//   alarm off / action (KEY_POWER 116) on adc_keypad.
var codes = map[uint16]Name{
	114: VolumeDown,
	115: VolumeUp,
	116: Action,
	473: Mute,
}

// notButtons are input devices that are not buttons: the Bluetooth remote and the virtual keypad
// are not physical buttons on the device.
var notButtons = map[string]bool{
	"input_btrcu": true,
	"aml_vkeypad": true,
}
