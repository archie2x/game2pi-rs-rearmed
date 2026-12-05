# make build      cross-build source/ on the Mac (build/stage)
# make install    copy it to the Pi (settings: tools/install.sh)
build:
	tools/build.py

install:
	tools/install.sh

.PHONY: build install
