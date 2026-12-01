# Короткие команды для разработки и сборки.
PY ?= python3
VERSION := $(shell grep -oP '^APP_VERSION = "\K[^"]+' youtube_downloader.py)

.PHONY: help run check deb exe dist clean

help:
	@echo "make run    — запустить GUI"
	@echo "make check  — проверка синтаксиса (pyflakes)"
	@echo "make deb    — собрать .deb для Ubuntu ($(VERSION))"
	@echo "make exe    — собрать установщик Windows ($(VERSION))"
	@echo "make dist   — собрать оба пакета"
	@echo "make clean  — удалить артефакты сборки"

run:
	$(PY) youtube_downloader.py

check:
	$(PY) -m py_compile youtube_downloader.py
	$(PY) -m pyflakes youtube_downloader.py

deb:
	./packaging/build_deb.sh

exe:
	./packaging/windows/build_exe.sh

dist: deb exe

clean:
	rm -rf packaging/dist packaging/build packaging/windows/build __pycache__
