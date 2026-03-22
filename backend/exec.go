package main

import "os/exec"

func newOSCommand(name string, args ...string) *exec.Cmd {
	return exec.Command(name, args...)
}
