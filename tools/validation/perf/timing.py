"""Process-level measurement and opt-in NVIDIA telemetry on allocated devices."""

import ctypes
import datetime
import math
import os
import platform
import re
import subprocess
import threading
import time

from signature import check

MIB = 2**20


def utc():
    return datetime.datetime.now(datetime.UTC).isoformat(timespec="milliseconds")


def text(*command):
    return subprocess.check_output(
        command, text=True, timeout=15, stderr=subprocess.STDOUT
    ).strip()


def platform_info():
    system = platform.system()
    check(system in ("Linux", "Darwin"), "unsupported system")
    info = {
        "system": system,
        "machine": platform.machine(),
        "release": platform.release(),
        "cpus": os.cpu_count(),
        "python": platform.python_version(),
        "rss_unit": "bytes" if system == "Darwin" else "KiB",
    }
    if system == "Darwin":
        for key in (
            "machdep.cpu.brand_string",
            "hw.memsize",
            "hw.physicalcpu",
            "hw.logicalcpu",
            "hw.perflevel0.physicalcpu",
            "hw.perflevel1.physicalcpu",
        ):
            try:
                info[key] = text("sysctl", "-n", key)
            except subprocess.CalledProcessError:
                info[key] = "unknown"
        info["macos"] = platform.mac_ver()[0]
    else:
        info["affinity"] = sorted(os.sched_getaffinity(0))
        info["memory"] = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        info["cpu"] = text("lscpu")
    return info


def conditions():
    ret = {"utc": utc(), "loads": os.getloadavg()}
    if platform.system() == "Darwin":
        for name, flag in (("power", "-g"), ("thermal", "-g")):
            args = [flag] if name == "power" else [flag, "therm"]
            try:
                ret[name] = text("pmset", *args)
            except subprocess.CalledProcessError:
                ret[name] = "unknown"
        try:
            ret["supply"] = text("pmset", "-g", "batt").splitlines()[0]
        except subprocess.CalledProcessError:
            ret["supply"] = "unknown"
    return ret


def rss_mib(raw, system):
    check(system in ("Linux", "Darwin") and raw > 0, "unknown peak memory unit")
    return raw / (MIB if system == "Darwin" else 1024)


def validate_cards(devices):
    if not devices:
        return []
    check(
        re.fullmatch(r"(0|[1-9]\d*)(,(0|[1-9]\d*))*", devices) is not None,
        "invalid devices",
    )
    ids = [int(k) for k in devices.split(",")]
    check(len(set(ids)) == len(ids), "repeated devices")
    return ids


def cuda_query(field, devices):
    s = text(
        "nvidia-smi",
        "-i",
        devices,
        "--query-gpu=" + field,
        "--format=csv,noheader,nounits",
    )
    return [list(map(str.strip, r.split(","))) for r in s.splitlines()]


class GPU:
    def __init__(self, devices):
        self.devices = devices
        self.ids = validate_cards(devices)
        check(
            platform.system() == "Linux"
            and self.ids
            and "CUDA_VISIBLE_DEVICES" not in os.environ,
            "require native, unremapped CUDA ordinals",
        )
        self.info = cuda_query(
            "index,uuid,pci.bus_id,name,driver_version,memory.total,memory.used",
            devices,
        )
        check(sorted(int(x[0]) for x in self.info) == sorted(self.ids), "missing GPU")
        self.done = threading.Event()
        self.samples = []
        self.error = None
        self.thread = threading.Thread(target=self.sample, daemon=True)

    def sample(self):
        try:
            while not self.done.is_set():
                readings = cuda_query("index,memory.used,utilization.gpu", self.devices)
                active = text(
                    "nvidia-smi",
                    "--query-compute-apps=gpu_uuid,pid,used_memory",
                    "--format=csv,noheader,nounits",
                )
                rows = {}
                for r in active.splitlines():
                    device, pid, used = map(str.strip, r.split(","))
                    if pid == str(self.pid):
                        rows[device] = int(used)
                if self.done.is_set():
                    break
                self.samples.append((time.monotonic_ns(), readings, rows))
                self.done.wait(0.2)
        except Exception as e:  # noqa: BLE001 - re-raised on the main thread
            self.error = e

    def begin(self, pid):
        self.pid = pid
        self.thread.start()

    def finish(self):
        self.done.set()
        self.thread.join()
        if self.error is not None:
            raise self.error
        return summarize_gpu(self.info, self.samples)


def summarize_gpu(info, samples):
    result = {}
    for i, uuid, bus, name, driver, total, initial in info:
        rows = [
            (int(used), int(util), pids.get(uuid, 0))
            for _, data, pids in samples
            for card, used, util in data
            if card == i
        ]
        active = [r for r in rows if r[1] > 0 and r[2] > 0]
        check(active, f"no confirmed CUDA activity on device {i}")
        result[i] = {
            "uuid": uuid,
            "pci_bus": bus,
            "gpu": name,
            "driver": driver,
            "memory_mib": int(total),
            "baseline_mib": int(initial),
            "samples": len(rows),
            "active": len(active),
            "peak_mib": max(r[0] for r in rows),
            "max_utilization": max(r[1] for r in active),
            "pid_peak_mib": max(r[2] for r in rows),
        }
    return result


def cpu_ticks():
    """System-wide busy and idle ticks. Only aggregate counters, no user commands."""
    if platform.system() == "Linux":
        with open("/proc/stat", encoding="ascii") as stream:
            fields = list(map(int, stream.readline().split()[1:9]))
        idle = fields[3] + fields[4]
        return sum(fields) - idle, idle
    # mach/processor_info.h, PROCESSOR_CPU_LOAD_INFO. Sum the four ticks
    # of each processor. host_statistics can return a cached snapshot
    # across an entire short trial. Never infer zero pressure from that.
    lib = ctypes.CDLL(None)
    port = lib.mach_host_self()
    task = ctypes.c_uint.in_dll(lib, "mach_task_self_")
    cpus, count = ctypes.c_uint(), ctypes.c_uint()
    data = ctypes.POINTER(ctypes.c_uint)()
    try:
        rc = lib.host_processor_info(
            port, 2, ctypes.byref(cpus), ctypes.byref(data), ctypes.byref(count)
        )
        check(rc == 0 and bool(data), "Mach processor load unavailable")
        try:
            return processor_ticks(data[: count.value], cpus.value)
        finally:
            size = ctypes.c_size_t(count.value * ctypes.sizeof(ctypes.c_uint))
            check(lib.vm_deallocate(task, data, size) == 0, "Mach array release")
    finally:
        lib.mach_port_deallocate(task, port)


def processor_ticks(readings, cpus):
    check(
        cpus == os.cpu_count() and len(readings) == 4 * cpus and cpus > 0,
        "unexpected Mach processor array",
    )
    idle = sum(readings[2::4])
    return sum(readings) - idle, idle


def background(before, after, cpu, elapsed):
    busy, idle = [x - y for x, y in zip(after, before, strict=True)]
    if min(busy, idle) < 0 or busy + idle == 0:
        return None
    return max(0.0, os.cpu_count() * busy / (busy + idle) - cpu / elapsed)


def measure(command, env, stdout, stderr, devices=None):
    gpu = GPU(devices) if devices else None
    before = conditions()
    with stdout.open("xb") as out, stderr.open("xb") as err:
        system_start = cpu_ticks()
        start = time.monotonic_ns()
        with subprocess.Popen(
            command, env=env, stdout=out, stderr=err, stdin=subprocess.DEVNULL
        ) as p:
            try:
                if gpu:
                    gpu.begin(p.pid)
                pid, status, usage = os.wait4(p.pid, 0)
                end = time.monotonic_ns()
                p.returncode = os.waitstatus_to_exitcode(status)
            except BaseException:
                p.kill()
                p.wait()
                if gpu:
                    gpu.done.set()
                raise
    system_end = cpu_ticks()
    telemetry = gpu.finish() if gpu else {}
    elapsed = (end - start) / 1e9
    check(
        pid == p.pid and p.returncode == 0 and elapsed > 0,
        f"process status {p.returncode}, inspect {stderr.name}",
    )
    return {
        "start": before,
        "end": conditions(),
        "wall": elapsed,
        "cpu": usage.ru_utime + usage.ru_stime,
        "background_cores": background(
            system_start, system_end, usage.ru_utime + usage.ru_stime, elapsed
        ),
        "user": usage.ru_utime,
        "system": usage.ru_stime,
        "rss_mib": rss_mib(usage.ru_maxrss, platform.system()),
        "major_faults": usage.ru_majflt,
        "minor_faults": usage.ru_minflt,
        "swaps": usage.ru_nswap,
        "involuntary_switches": usage.ru_nivcsw,
        "gpu": telemetry,
    }


def cli_times(stdout, stderr, n, wall):
    parts = stdout.read_text().split()
    check(len(parts) == 3 and int(parts[0]) == n, "wrong row count")
    total, rate = map(float, parts[1:])
    timings = re.findall(
        r"^startup=(\S+) batch_work=(\S+) other=(\S+)$",
        stderr.read_text(),
        re.MULTILINE,
    )
    check(len(timings) == 1, "missing or duplicate CLI timing")
    startup, batch, other = map(float, timings[0])
    check(
        all(math.isfinite(x) and x > 0 for x in (total, rate, batch, startup))
        and abs(total * rate / n - 1) < 2e-5
        and total > startup
        and total <= wall * 1.00002
        and abs((startup + batch + other) / total - 1) < 2e-5,
        "inconsistent CLI timing",
    )
    return {
        "loaded": total - startup,
        "reported": total,
        "startup": startup,
        "batch": batch,
        "other": other,
        "calls": 1,
    }
