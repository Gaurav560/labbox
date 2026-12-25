package main

import (
	"bytes"
	"context"
	"errors"
	"os"
	"os/exec"
	"syscall"
	"time"
)

// A finished program: what it printed and how it ended.
type process struct {
	stdout, stderr string
	code           int
	killed         bool // the system killed it (no memory left)
	tooLong        bool // it was still running after stopAfter
}

// stopAfter is a little more than the kit's own limit: the kit can say on which line the code still was, so it goes first.
const stopAfter = 15 * time.Second

func goTool(dir string, args ...string) process {
	return start(context.Background(), dir, nil, "go", args...)
}

func runProgram(dir string, env []string, name string, args ...string) process {
	return runFor(stopAfter, dir, env, name, args...)
}

func runFor(most time.Duration, dir string, env []string, name string, args ...string) process {
	os.MkdirAll(dir, 0o755)
	ctx, cancel := context.WithTimeout(context.Background(), most)
	defer cancel()
	return start(ctx, dir, env, name, args...)
}

func start(ctx context.Context, dir string, env []string, name string, args ...string) process {
	cmd := exec.CommandContext(ctx, name, args...)
	cmd.Dir = dir
	cmd.Env = append(os.Environ(), env...)
	cmd.WaitDelay = time.Second
	var out, errOut limited
	cmd.Stdout, cmd.Stderr = &out, &errOut
	err := cmd.Run()
	p := process{stdout: out.String(), stderr: errOut.String(), tooLong: ctx.Err() != nil}
	if exit, ok := errors.AsType[*exec.ExitError](err); ok {
		p.code = exit.ExitCode()
		status, _ := exit.Sys().(syscall.WaitStatus)
		p.killed = status.Signaled() && !p.tooLong
	} else if err != nil {
		p.code = -1
	}
	return p
}

// limited keeps the first part of what a program prints: an endless loop with a Println in it must not fill the memory.
type limited struct{ bytes.Buffer }

func (l *limited) Write(p []byte) (int, error) {
	const most = 256 << 10
	if room := most - l.Len(); room > 0 {
		l.Buffer.Write(p[:min(room, len(p))])
	}
	return len(p), nil
}
