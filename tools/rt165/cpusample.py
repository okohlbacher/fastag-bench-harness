"""CPU sampler for tools/rt165/run.sh: every INTERVAL s one line
    epoch node_busy_cpus mine_cpus others_cpus load1 used_gb avail_gb
node_busy from /proc/stat (reliable); mine/others from the per-process CPU time (utime+stime) summed by owner, mine =
this uid. The per-owner columns are indicative only: processes that start and end between samples are missed, and the
2026-11-28 runs (with cutime+cstime added) double-counted reaped children and spiked; summary.py therefore reports other
users' CPU as node_busy minus the own CPU of record.json. Runs until SIGTERM.

    python3 -I cpusample.py OUT [INTERVAL]
"""
import os, sys, time

HZ = os.sysconf("SC_CLK_TCK"); ME = os.getuid()


def node():
    v = list(map(int, open("/proc/stat").readline().split()[1:]))
    return sum(v[:8]) - v[3] - v[4]


def procs():
    out = {}
    for p in os.listdir("/proc"):
        if not p.isdigit():
            continue
        try:
            uid = os.stat("/proc/" + p).st_uid
            s = open(f"/proc/{p}/stat").read(); f = s[s.rfind(")") + 2:].split()
            out[int(p)] = (uid, int(f[11]) + int(f[12]), int(f[19]))
        except (OSError, IndexError, ValueError):
            pass
    return out


def mem():
    m = {}
    for line in open("/proc/meminfo"):
        k, v = line.split(":", 1); m[k] = int(v.split()[0])
    return (m["MemTotal"] - m["MemAvailable"]) / 2**20, m["MemAvailable"] / 2**20


def main():
    out = open(sys.argv[1], "a", buffering=1); dt = float(sys.argv[2]) if len(sys.argv) > 2 else 10
    t_prev, n_prev, p_prev = time.time(), node(), procs()
    while True:
        time.sleep(dt)
        t, n, p = time.time(), node(), procs(); el = t - t_prev
        mine = others = 0
        for pid, (uid, c, st) in p.items():
            old = p_prev.get(pid)
            d = c - old[1] if old and old[2] == st else c   # new process (or pid reused): all of its time
            if uid == ME:
                mine += d
            else:
                others += d
        used, avail = mem()
        out.write(f"{int(t)} {(n - n_prev) / HZ / el:.1f} {mine / HZ / el:.1f} {others / HZ / el:.1f} "
                  f"{open('/proc/loadavg').read().split()[0]} {used:.0f} {avail:.0f}\n")
        t_prev, n_prev, p_prev = t, n, p


if __name__ == "__main__":
    main()
