BIN := sinty-powerd
PREFIX ?= /usr
FOUNDATION ?= foundation
OUT ?= build
FOUNDATIONC ?= foundationc
SCRATCH ?= $(CURDIR)/.test

.PHONY: all build test check install clean

all: build

build:
	$(FOUNDATION) build . -o $(OUT)

test:
	rm -rf $(SCRATCH) && mkdir -p $(SCRATCH)/history
	python3 core/testdata/supplies.py $(SCRATCH)/supplies
	python3 core/testdata/machines.py $(SCRATCH)/machines
	python3 core/testdata/scenarios.py $(SCRATCH)/scenarios
	POWER_FIXTURES=$(SCRATCH)/supplies POWER_REFERENCE=$(CURDIR)/core/testdata/supplies.txt \
		POWER_MACHINES=$(SCRATCH)/machines POWER_MACHINES_REFERENCE=$(CURDIR)/core/testdata/machines.txt \
		POWER_SCENARIOS=$(SCRATCH)/scenarios POWER_SCENARIOS_REFERENCE=$(CURDIR)/core/testdata/scenarios.txt \
		POWER_HISTORY_STATE=$(SCRATCH)/history POWER_HISTORY_REFERENCE=$(CURDIR)/core/testdata/history.txt \
		$(FOUNDATION) test .
	rm -rf $(SCRATCH)

check:
	$(FOUNDATIONC) format --check core && $(FOUNDATIONC) lint core
	$(FOUNDATIONC) format --check sinty-powerd && $(FOUNDATIONC) lint sinty-powerd

install: build
	install -Dm755 $(OUT)/$(BIN) $(DESTDIR)$(PREFIX)/libexec/$(BIN)
	install -Dm644 packaging/sinty-powerd.service $(DESTDIR)$(PREFIX)/lib/systemd/system/sinty-powerd.service
	install -Dm644 packaging/sinty-powerd.conf $(DESTDIR)$(PREFIX)/share/dbus-1/system.d/sinty-powerd.conf
	for n in org.freedesktop.UPower org.freedesktop.UPower.PowerProfiles net.hadess.PowerProfiles; do \
		install -Dm644 packaging/$$n.service $(DESTDIR)$(PREFIX)/share/dbus-1/system-services/$$n.service; \
	done

clean:
	rm -rf $(OUT) $(SCRATCH)
