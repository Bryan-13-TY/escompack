-include gns3.mk

# Inyector del reenvío a GNS3: se ejecuta en WSL, fuera de Docker (ver
# backend/scripts/injector.py). Puerto: INJECTOR_PORT=8765 make inyector
INJECTOR_PORT ?= 8765

.PHONY: inyector
inyector:
	python3 backend/scripts/injector.py --port $(INJECTOR_PORT)
