//go:build !iris

package segclock

// findIris returns nil on devices that are not the Iris.
func findIris() *Clock { return nil }

// WeatherIconFor returns -1 on non-Iris builds.
func WeatherIconFor(string) int { return -1 }
