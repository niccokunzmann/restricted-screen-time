from child_time_keeper.sleepwatch import SleepWatch


class Clocks:
    def __init__(self):
        self.boot = self.mono = 100.0

    def run(self, seconds):
        self.boot += seconds
        self.mono += seconds

    def standby(self, seconds):
        self.boot += seconds  # only CLOCK_BOOTTIME counts time in standby


def watch(clocks):
    return SleepWatch(boottime=lambda: clocks.boot, monotonic=lambda: clocks.mono)


def test_running_is_not_standby():
    clocks = Clocks()
    w = watch(clocks)
    clocks.run(30)
    assert w.supported
    assert w.slept() == 0


def test_standby_is_noticed_once():
    clocks = Clocks()
    w = watch(clocks)
    clocks.run(5)
    clocks.standby(600)
    clocks.run(1)
    assert w.slept() == 600
    clocks.run(10)
    assert w.slept() == 0


def test_clock_noise_is_not_standby():
    clocks = Clocks()
    w = watch(clocks)
    clocks.standby(0.3)
    assert w.slept() == 0


def test_this_computer():
    w = SleepWatch()
    assert w.slept() == 0  # no standby while the test runs
